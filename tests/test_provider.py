"""Exercise the installed SDK against a synthetic in-process transport."""

import asyncio
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_coordinator import Coordinator, Step, run_workflow
from agent_coordinator.cli import _batch, _parser


@unittest.skipUnless(importlib.util.find_spec("openai"), "optional OpenAI SDK")
class ProviderTests(unittest.IsolatedAsyncioTestCase):
    refusal_status = "invalid_report"

    async def asyncSetUp(self):
        from openai import AsyncOpenAI

        try:
            import httpx2 as http
        except ImportError:
            import httpx as http
        from agent_coordinator.provider import openai_reviewers

        self.sent = []
        self.refusal = False
        self.message_status = "completed"
        self.http_error = False

        def respond(request):
            self.sent.append(json.loads(request.content))
            if self.http_error:
                return http.Response(500, json={"error": {"message": "private error"}})
            fields = dict(
                finding="Check date",
                evidence="L1",
                next_step="Confirm",
                limitation="Draft",
                verdict="attention",
            )
            content = (
                {"type": "refusal", "refusal": "No answer"}
                if self.refusal
                else {"type": "output_text", "text": json.dumps(fields), "annotations": []}
            )
            payload = {
                "id": "resp_example",
                "object": "response",
                "created_at": 1,
                "status": "completed",
                "model": "offline-test",
                "output": [
                    {
                        "type": "message",
                        "id": "msg_example",
                        "role": "assistant",
                        "status": self.message_status,
                        "content": [content],
                    }
                ],
                "parallel_tool_calls": False,
                "tool_choice": "none",
                "tools": [],
                "metadata": {},
            }
            return http.Response(200, json=payload)

        client = AsyncOpenAI(
            api_key="offline-only",
            base_url="https://example.invalid/v1",
            max_retries=0,
            http_client=http.AsyncClient(transport=http.MockTransport(respond)),
        )
        self.addAsyncCleanup(client.close)
        self.client = client
        self.reviewers = openai_reviewers(client, "offline-test", "en", ["reader", "editor"])
        self.steps = [
            Step("read", "reader", "Check the date."),
            Step("edit", "editor", "Summarize.", ("read",)),
        ]

    async def test_sdk_round_trip_and_data_boundary(self):
        out = await run_workflow("sample guide", self.steps, handlers=self.reviewers)
        self.assertEqual(out["stats"]["accepted"], 2, str(out))
        self.assertEqual(len(self.sent), 2)
        first, last = self.sent
        self.assertFalse(first["store"])
        self.assertEqual(first["text"]["format"]["type"], "json_schema")
        self.assertNotIn("sample guide", first["instructions"])
        self.assertEqual(json.loads(first["input"])["reports"], {})
        self.assertEqual(json.loads(last["input"])["reports"]["read"]["evidence"], "L1")

    async def test_refusal_prevents_handoff(self):
        self.refusal = True
        out = await run_workflow("sample", self.steps, handlers=self.reviewers)
        self.assertEqual([r["status"] for r in out["checks"]], [self.refusal_status, "blocked"])
        self.assertEqual(len(self.sent), 1)


@unittest.skipUnless(importlib.util.find_spec("agents"), "optional OpenAI Agents SDK")
class AgentTests(ProviderTests):
    refusal_status = "refused"

    async def asyncSetUp(self):
        await super().asyncSetUp()
        from agent_coordinator.agents_sdk import agents_reviewers

        self.reviewers = agents_reviewers(self.client, "offline-test", "ru", ["reader", "editor"])

    async def test_sdk_round_trip_and_data_boundary(self):
        out = await run_workflow("sample guide", self.steps, handlers=self.reviewers)
        self.assertEqual(out["stats"]["accepted"], 2, str(out))
        first, last = self.sent
        self.assertIn("Russian", first["instructions"])
        self.assertIn("reader", first["instructions"])
        self.assertNotIn("sample guide", first["instructions"])
        self.assertIn("editor", last["instructions"])
        self.assertFalse(first["store"])
        self.assertFalse(first.get("tools"))
        self.assertEqual(first["max_output_tokens"], 1500)
        self.assertEqual(first["text"]["format"]["type"], "json_schema")
        self.assertEqual(json.loads(first["input"][0]["content"])["reports"], {})
        self.assertEqual(
            json.loads(last["input"][0]["content"])["reports"]["read"]["evidence"], "L1"
        )

    async def test_one_sdk_request_for_overlapping_submissions(self):
        async with Coordinator(self.reviewers, max_calls=1) as desk:
            desk.assign("doc", 1, "reader", "Example")
            reports = await asyncio.gather(*(desk.submit("doc", "Check dates") for _ in range(5)))
            self.assertEqual(len(self.sent), 1)
            self.assertEqual(desk.stats.shared, 4)
            self.assertTrue(all(r == reports[0] for r in reports))

    async def test_sdk_error_does_not_retry_or_expose_response(self):
        self.http_error = True
        out = await run_workflow("sample", self.steps, handlers=self.reviewers)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual([r["status"] for r in out["checks"]], ["reviewer_error", "blocked"])
        self.assertNotIn("private error", json.dumps(out))

    async def test_cli_builds_agents_and_records_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "doc.md"
            path.write_text("test document", encoding="utf-8")
            args = _parser().parse_args(
                [
                    "review",
                    str(path),
                    "--provider",
                    "agents",
                    "--allow-remote",
                    "--model",
                    "offline-test",
                    "--checks",
                    "dates",
                    "--max-calls",
                    "1",
                ]
            )
            with (
                patch.dict(os.environ, {"OPENAI_API_KEY": "offline-only"}),
                patch("openai.AsyncOpenAI", return_value=self.client) as factory,
            ):
                report = await _batch(args)
        self.assertEqual(factory.call_args.kwargs["max_retries"], 0)
        self.assertEqual(report["checks"][0]["status"], "accepted")
        self.assertEqual([e["event"] for e in report["trace"]], ["start", "finish"])
        self.assertEqual(len(self.sent), 1)
        self.assertIn("dates", self.sent[0]["instructions"])
        self.assertIsInstance(self.sent[0]["input"], list)

    async def test_incomplete_message_blocks_editor(self):
        self.message_status = "incomplete"
        out = await run_workflow("sample", self.steps, handlers=self.reviewers)
        self.assertEqual([r["status"] for r in out["checks"]], ["invalid_report", "blocked"])
        self.assertEqual(len(self.sent), 1)

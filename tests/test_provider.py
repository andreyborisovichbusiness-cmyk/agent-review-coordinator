"""Exercise the installed SDK against a synthetic in-process transport."""

import importlib.util
import json
import unittest

from agent_coordinator import Step, run_workflow


@unittest.skipUnless(importlib.util.find_spec("openai"), "optional OpenAI SDK")
class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from openai import AsyncOpenAI

        try:
            import httpx2 as http
        except ImportError:
            import httpx as http
        from agent_coordinator.provider import openai_reviewers

        self.sent = []
        self.refusal = False

        def respond(request):
            self.sent.append(json.loads(request.content))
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
                        "status": "completed",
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
        self.assertEqual([r["status"] for r in out["checks"]], ["invalid_report", "blocked"])
        self.assertEqual(len(self.sent), 1)

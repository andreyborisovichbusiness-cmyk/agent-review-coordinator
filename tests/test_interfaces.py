import contextlib
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from agent_coordinator import parse_plan
from agent_coordinator.cli import main
from agent_coordinator.studio import Handler, make_server


def invoke(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "guide.md"
        self.file.write_text("TODO\n04/05/27", encoding="utf-8-sig")

    def test_json_and_exit_codes(self):
        status, out, _ = invoke("review", str(self.file), "--json", "--fail-on-attention")
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(out)["provider"], "local")
        self.assertEqual(
            invoke("review", str(self.file), "--checks", "links", "--fail-on-attention")[0], 0
        )
        self.assertEqual(invoke("review", str(self.file), "--max-calls", "2")[0], 2)

    def test_review_rejects_invalid_timeout_and_limit(self):
        cases = [
            ("--timeout", "nan", "timeout"),
            ("--timeout", "inf", "timeout"),
            ("--timeout", "0", "timeout"),
            ("--limit", "0", "limit"),
            ("--limit", "-1", "limit"),
        ]
        for option, value, name in cases:
            with self.subTest(option=option, value=value):
                with patch("agent_coordinator.cli.review_document") as review_mock:
                    status, out, err = invoke(
                        "review", str(self.file), "--checks", "dates", option, value, "--json"
                    )
                review_mock.assert_not_called()
                self.assertEqual(status, 2)
                self.assertEqual(out, "")
                self.assertIn(name, err.lower())
                self.assertIn("positive", err.lower())

        status, out, err = invoke(
            "review",
            str(self.file),
            "--checks",
            "dates",
            "--timeout",
            "45",
            "--limit",
            "1",
            "--json",
        )
        self.assertEqual((status, err), (0, ""))
        result = json.loads(out)
        self.assertEqual(result["provider"], "local")
        self.assertEqual(len(result["checks"]), 1)
        check = result["checks"][0]
        self.assertEqual(check["reviewer"], "dates")
        self.assertEqual(check["status"], "accepted")
        self.assertEqual(check["report"]["verdict"], "attention")

    def test_exit_precedence_finding_and_incomplete(self):
        accepted = {
            "name": "dates",
            "reviewer": "dates",
            "status": "accepted",
            "report": {
                "verdict": "attention",
                "finding": "Ambiguous date",
                "evidence": "L2",
                "next_step": "clarify",
                "limitation": "date format only",
            },
        }
        timed_out = {"name": "links", "reviewer": "links", "status": "timeout"}
        for rows in ([accepted, timed_out], [timed_out, accepted]):
            result = {"checks": rows, "stats": {"calls": 2}}
            with patch("agent_coordinator.cli._batch", return_value=result):
                code, out, err = invoke("review", str(self.file), "--fail-on-attention")
                self.assertEqual((code, err), (3, ""))
                self.assertIn("Ambiguous date", out)
                code, out, err = invoke("review", str(self.file), "--json", "--fail-on-attention")
            self.assertEqual((code, err), (3, ""))
            payload = json.loads(out)
            self.assertEqual(payload["checks"], rows)
            self.assertEqual(payload["stats"]["calls"], 2)
        control = {"checks": [accepted], "stats": {"calls": 1}}
        with patch("agent_coordinator.cli._batch", return_value=control):
            self.assertEqual(invoke("review", str(self.file), "--fail-on-attention")[0], 1)
            self.assertEqual(invoke("review", str(self.file))[0], 0)

    def test_blocked_steps_show_only_direct_blockers(self):
        step = {
            "name": "summary",
            "reviewer": "editor",
            "status": "blocked",
            "needs": ["dates", "links"],
        }
        for fields, suffix in [
            ({"blocked_by": ["links"]}, " (blocked by links)"),
            ({"blocked_by": ["links", "dates"]}, " (blocked by links, dates)"),
            ({}, ""),
            ({"blocked_by": []}, ""),
            ({"blocked_by": "links"}, ""),
            ({"blocked_by": ["links", "missing"]}, ""),
            ({"blocked_by": ["links", "links"]}, ""),
            ({"blocked_by": ["links", {}]}, ""),
            ({"blocked_by": ["links"], "needs": "links"}, ""),
            ({"blocked_by": ["bad\x1b[2J"], "needs": ["bad\x1b[2J"]}, ""),
        ]:
            result = {"checks": [step | fields], "stats": {"calls": 2}}
            with (
                self.subTest(fields=fields),
                patch("agent_coordinator.cli._batch", return_value=result),
            ):
                self.assertEqual(
                    invoke("review", str(self.file)),
                    (3, f"[summary] blocked{suffix}\nCalls — 2 / 3\n", ""),
                )

    def test_blocked_json_keeps_workflow_fields(self):
        step = {
            "reviewer": "editor",
            "status": "blocked",
            "needs": ["links"],
            "blocked_by": ["links"],
        }
        result = {"checks": [step], "stats": {"calls": 1}}
        expected = json.dumps(result | {"provider": "local"}, indent=2) + "\n"
        with patch("agent_coordinator.cli._batch", return_value=result):
            code, out, err = invoke("review", str(self.file), "--json")
        self.assertEqual((code, err), (3, ""))
        self.assertEqual(out, expected)

    def test_remote_requires_explicit_consent_model_and_key(self):
        with patch.dict(os.environ, {}, clear=True):
            for args in [
                ["--provider", "openai"],
                ["--provider", "agents", "--allow-remote"],
                ["--provider", "agents", "--model", "offline"],
                ["--provider", "agents", "--model", "offline", "--allow-remote"],
                ["--allow-remote"],
                ["--provider", "openai", "--model", "example"],
                ["--provider", "openai", "--allow-remote", "--model", "example"],
            ]:
                self.assertEqual(invoke("review", str(self.file), *args)[0], 2)

    def test_bad_input(self):
        self.file.write_bytes(b"\xff")
        self.assertEqual(invoke("review", str(self.file))[0], 2)
        self.assertEqual(invoke("review", str(self.file.parent))[0], 2)

    def test_studio_port_boundaries(self):
        with patch("agent_coordinator.studio.serve") as serve:
            for port in ("-1", "65536"):
                with self.subTest(port=port):
                    code, out, err = invoke("studio", "--port", port)
                    self.assertEqual(code, 2)
                    self.assertEqual(out, "")
                    self.assertIn("port must be between 0 and 65535", err)
                    serve.assert_not_called()

            for port, language in ((0, "en"), (65535, "ru")):
                with self.subTest(port=port, language=language):
                    serve.reset_mock()
                    code, out, err = invoke("studio", "--port", str(port), "--lang", language)
                    self.assertEqual((code, out, err), (0, "", ""))
                    serve.assert_called_once_with(port, language, False)

    def test_benchmark_output_and_limits(self):
        self.assertIn("Coordinated", invoke("benchmark", "--rounds", "1")[1])
        report = json.loads(invoke("benchmark", "--rounds", "2", "--json")[1])
        self.assertEqual(report["rounds"], 2)
        self.assertEqual(report["scenarios"][0]["requests"], 24)
        for value in ("0", "101"):
            self.assertEqual(invoke("benchmark", "--rounds", value)[0], 2)

    def test_sanitize_terminal_control_characters(self):
        self.file.write_text("\x1b[31mTODO", encoding="utf-8")
        self.assertNotIn("\x1b", invoke("review", str(self.file))[1])

    def test_plan_and_demo(self):
        plan = self.file.with_suffix(".json")
        plan.write_text(
            json.dumps(
                {"steps": [{"name": "check", "question": "Review dates", "reviewer": "dates"}]}
            ),
            encoding="utf-8",
        )
        result = invoke("review", str(self.file), "--plan", str(plan), "--json")
        self.assertEqual(json.loads(result[1])["checks"][0]["name"], "check")
        self.assertEqual(json.loads(invoke("demo")[1])["current"], "10:00")

    def test_stdin_utf8_bom_and_byte_limits(self):
        args = ("review", "-", "--checks", "links", "--json", "--fail-on-attention")

        def run_stdin(payload: bytes):
            wrapper = io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8")
            with patch.object(sys, "stdin", wrapper):
                return invoke(*args)

        status, out, err = run_stdin(b"\xef\xbb\xbf[link](#)")
        self.assertEqual(status, 1)
        self.assertEqual(err, "")
        report = json.loads(out)
        evidence = report["checks"][0]["report"]["evidence"]
        self.assertIn("[link](#)", evidence)
        self.assertNotIn("\ufeff", evidence)

        status, out, err = run_stdin(b"a" * 64_000)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(json.loads(out)["provider"], "local")

        for payload in (b"a" * 64_001, b"\xff"):
            with self.subTest(size=len(payload), sample=payload[:4]):
                status, out, err = run_stdin(payload)
                self.assertEqual(status, 2)
                self.assertEqual(out, "")
                self.assertTrue(err.strip())

    def test_checks_validation_errors_and_whitespace_trimming(self):
        cases = [
            ("date\x1b[31m,links", "unknown", "dates, links, clarity"),
            ("dates,,links", "empty", "dates, links, clarity"),
            ("", "empty", "dates, links, clarity"),
            ("dates,dates", "only once", "dates, links, clarity"),
        ]
        for raw, expected_kind, expected_valid in cases:
            for extra in ((), ("--json",)):
                with self.subTest(raw=raw, extra=extra):
                    with patch("agent_coordinator.cli.review_document") as review_mock:
                        status, out, err = invoke("review", str(self.file), "--checks", raw, *extra)
                    review_mock.assert_not_called()
                    self.assertEqual(status, 2)
                    self.assertEqual(out, "")
                    self.assertIn(expected_kind, err.lower())
                    self.assertIn(expected_valid, err)
                    self.assertNotIn("date\x1b", err)

        status, out, err = invoke("review", str(self.file), "--checks", " dates , links ", "--json")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(
            [c["reviewer"] for c in json.loads(out)["checks"]],
            ["dates", "links"],
        )

        # Provider consent checks still fire before --checks validation fails or calls providers.
        status, out, err = invoke(
            "review", str(self.file), "--provider", "openai", "--checks", "typo"
        )
        self.assertEqual(status, 2)
        self.assertEqual(out, "")
        self.assertIn("--allow-remote", err)


class RejectedPostTests(unittest.TestCase):
    def handler(self, length):
        handler = object.__new__(Handler)
        handler.headers = http.client.HTTPMessage()
        handler.headers["Content-Length"] = length
        handler.connection = Mock()
        handler.rfile = io.BytesIO(b"{}extra")
        handler._reply = Mock()
        return handler

    def test_sends_rejection_before_discarding_only_the_declared_body(self):
        handler = self.handler("2")
        handler._reply.side_effect = lambda _: self.assertEqual(handler.rfile.tell(), 0)
        handler._reject_post(403)
        handler._reply.assert_called_once_with(403)
        self.assertTrue(handler.close_connection)
        self.assertEqual(handler.rfile.read(), b"extra")

    def test_never_drains_ambiguous_or_oversized_bodies(self):
        for size, extra in [
            ("400000", {}),
            ("invalid", {}),
            ("2", {"Content-Length": "2"}),
            ("2", {"Transfer-Encoding": "chunked"}),
        ]:
            with self.subTest(size=size, extra=extra):
                handler = self.handler(size)
                for key, value in extra.items():
                    handler.headers[key] = value
                handler._reject_post(415)
                handler._reply.assert_called_once_with(415)
                self.assertEqual(handler.rfile.tell(), 0)


class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, path, body=None, **headers):
        host = f"127.0.0.1:{self.server.server_port}"
        client = http.client.HTTPConnection(host, timeout=4)
        self.addCleanup(client.close)
        base = {"Origin": "http://" + host, "Content-Type": "application/json", "X-Review": "local"}
        client.request("GET" if body is None else "POST", path, body, base | headers)
        response = client.getresponse()
        return response.status, response.read(), response.headers

    def test_static_assets(self):
        for path in ("/?lang=ru", "/app.js", "/activity.js", "/app.css"):
            status, content, headers = self.request(path)
            self.assertEqual(status, 200)
            self.assertTrue(content)
            self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(self.request("/other")[0], 404)

    def test_replay_lab_serves_only_its_assets(self):
        for path, mime, marker in [
            ("/lab/?lang=ru", "text/html", b'id="scrub"'),
            ("/lab/lab.css", "text/css", b".transport"),
            ("/lab/engine.js", "text/javascript", b"museumRun"),
            ("/lab/lab.js", "text/javascript", b"museumRun"),
            ("/lab/?scene=workflow", "text/html", b'id="restoreLinks"'),
            ("/lab/workflow.js", "text/javascript", b"editorRun"),
            ("/lab/outcomes.json", "application/json", b'"blocked_by"'),
        ]:
            with self.subTest(path=path):
                status, content, headers = self.request(path)
                self.assertEqual(status, 200)
                self.assertEqual(headers.get_content_type(), mime)
                self.assertIn(marker, content)
                self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(self.request("/lab/unknown.js")[0], 404)
        self.assertEqual(self.request("/lab/?lang=ru", Host="example.org")[0], 403)

    def test_origin_host_and_explicit_json(self):
        for header in [
            {"Origin": "https://example.org"},
            {"Host": "example.org"},
            {"X-Review": "missing"},
        ]:
            self.assertEqual(self.request("/api/review", b"{}", **header)[0], 403)
        self.assertEqual(
            self.request("/api/review", b"{}", **{"Content-Type": "text/plain"})[0], 415
        )
        self.assertEqual(self.request("/api/review", b"{}")[0], 400)

    def test_review_and_reusable_plan(self):
        doc = dict(text="TODO", language="ru", checks=["clarity"], revision=2, editor=True)
        code, raw, _ = self.request("/api/review", json.dumps(doc))
        self.assertEqual(code, 200)
        result = json.loads(raw)
        self.assertEqual(result["stats"]["calls"], 2)
        self.assertEqual([e["step"] for e in result["trace"]], ["clarity"] * 2 + ["summary"] * 2)
        self.assertEqual(parse_plan(result["plan"])[1].needs, ("clarity",))
        self.assertEqual(
            self.request("/api/review", json.dumps(doc | {"provider": "openai"}))[0], 400
        )

    def test_demo_route(self):
        self.assertEqual(json.loads(self.request("/api/demo", b"{}")[1])["stats"]["shared"], 1)

    def test_benchmark_has_no_client_controlled_provider_or_load(self):
        code, raw, _ = self.request("/api/benchmark", b"{}")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["provider"], "local")
        self.assertEqual(json.loads(raw)["rounds"], 10)
        for body in (b'{"provider":"agents"}', b'{"rounds":100}', b'{"text":"sample"}'):
            self.assertEqual(self.request("/api/benchmark", body)[0], 400)

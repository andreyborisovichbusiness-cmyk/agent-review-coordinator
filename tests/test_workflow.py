import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from agent_coordinator import Report, Step, parse_plan, review_document, run_workflow
from agent_coordinator.reviews import MAX_BYTES


class DocumentTests(unittest.IsolatedAsyncioTestCase):
    def test_lab_outcomes_match_the_package(self):
        root = Path(__file__).resolve().parents[1]
        saved = (root / "docs/lab/outcomes.json").read_text(encoding="utf-8")
        actual = subprocess.check_output(
            [sys.executable, str(root / "examples/replay_lab.py")], timeout=30
        )
        self.assertEqual(json.loads(actual), json.loads(saved))

    async def test_three_local_checks(self):
        result = await review_document("04/05/27\n[reference](#)\nTODO")
        self.assertEqual([c["report"]["verdict"] for c in result["checks"]], ["attention"] * 3)
        for index, row in enumerate(result["checks"], 1):
            self.assertIn(f"L{index}", row["report"]["evidence"])

    async def test_clean_russian_text(self):
        result = await review_document("Музей откроется 2027-05-04. [План](map.md)", language="ru")
        self.assertTrue(all(c["report"]["verdict"] == "pass" for c in result["checks"]))
        self.assertIn("Замечаний нет", result["checks"][0]["report"]["finding"])

    async def test_flagged_russian_text(self):
        text = "Открытие 04/05/27.\n[План](#)\nУТОЧНИТЬ название."
        result = await review_document(text, checks=["dates", "links", "clarity"], language="ru")
        self.assertEqual(
            [(c["reviewer"], c["status"], c["report"]["verdict"]) for c in result["checks"]],
            [
                ("dates", "accepted", "attention"),
                ("links", "accepted", "attention"),
                ("clarity", "accepted", "attention"),
            ],
        )
        expected = [
            ("Неоднозначная дата", "L1 · Открытие 04/05/27.", "Уточните", "числовые даты"),
            ("Ссылка без адреса", "L2 · [План](#)", "Замените заглушку", "простые ссылки"),
            (
                "Текст требует правки",
                "L3 · УТОЧНИТЬ название.",
                "Замените пометки",
                "Поиск пометок",
            ),
        ]
        for row, (finding, evidence, next_step, limitation) in zip(
            result["checks"], expected, strict=True
        ):
            with self.subTest(reviewer=row["reviewer"]):
                report = row["report"]
                self.assertIn(finding, report["finding"])
                self.assertEqual(report["evidence"], evidence)
                self.assertIn(next_step, report["next_step"])
                self.assertIn(limitation, report["limitation"])

    async def test_partial_failure_does_not_expose_exception(self):
        bad = AsyncMock(side_effect=RuntimeError("private traceback"))
        good = AsyncMock(return_value=Report("OK", "line 4", "check", "draft"))
        result = await review_document(
            "text", checks=["dates", "links"], handlers={"dates": bad, "links": good}
        )
        self.assertEqual([c["status"] for c in result["checks"]], ["reviewer_error", "accepted"])
        self.assertNotIn("private traceback", json.dumps(result))

    async def test_byte_limit_and_names(self):
        for text in ["", " ", "я" * (MAX_BYTES // 2 + 1)]:
            with self.assertRaises(ValueError):
                await review_document(text)
        for checks in [[], ["editor"], ["dates", "dates"]]:
            with self.assertRaises(ValueError):
                await review_document("text", checks=checks)

    async def test_reviewer_timeout(self):
        async def stall(doc, question):
            await asyncio.Event().wait()

        out = await review_document(
            "x", checks=["links"], handlers={"links": stall}, attempt_timeout=0.03
        )
        self.assertEqual(out["checks"][0]["status"], "timeout")

    async def test_long_lines_and_evidence_limit(self):
        doc = ("word " * 33 + "\n") * 50
        out = await review_document(doc, checks=["clarity"])
        self.assertTrue(out["checks"][0]["report"]["evidence"].endswith("+45"))

    async def test_clarity_evidence_keeps_first_marker(self):
        cases = [
            ("x" * 138 + " TODO", "TODO"),
            ("x" * 160 + " TODO " + "y" * 50 + " FIXME", "TODO"),
            ("   " + "界" * 160 + " TODO", "TODO"),
            ("TODO short", "TODO"),
        ]
        for line, marker in cases:
            result = await review_document(line, checks=["clarity"])
            evidence = result["checks"][0]["report"]["evidence"]
            self.assertIn(marker, evidence)
            self.assertLessEqual(len(evidence.split(" · ", 1)[1].strip("…")), 140)
        result = await review_document("word " * 40, checks=["clarity"])
        evidence = result["checks"][0]["report"]["evidence"]
        self.assertTrue(evidence.startswith("L1 · word"))

    async def test_clarity_evidence_keeps_first_long_sentence_after_short_sentences(self):
        prefix = "One short sentence. Another short sentence! Краткая заметка。 Good? " * 3
        control = " ".join(["word"] * 30)
        sentence = "Beginning " + " ".join(["слово"] * 30)
        later = "Later " + " ".join(["word"] * 31)
        doc = f"{prefix}{control}。\n   {prefix}\t\u2003{sentence}。 {later}   "
        result = await review_document(doc, checks=["clarity"])
        report = result["checks"][0]["report"]
        self.assertEqual(report["verdict"], "attention")
        self.assertEqual(report["evidence"], f"L2 · …{sentence[:140]}…")

    async def test_clarity_evidence_for_short_late_sentence_has_only_leading_ellipsis(self):
        prefix = "One short sentence. Another short sentence! " * 4
        sentence = " ".join(["a"] * 30 + ["z"])
        result = await review_document(f"{prefix}{sentence}", checks=["clarity"])
        report = result["checks"][0]["report"]
        self.assertEqual(report["verdict"], "attention")
        self.assertEqual(report["evidence"], f"L1 · …{sentence}")

    async def test_clarity_evidence_prioritizes_marker_over_long_sentence(self):
        sentence = "Beginning " + " ".join(["word"] * 30)
        line = f"{sentence}. {'x' * 160} TODO and FIXME"
        marker_end = line.index("TODO") + len("TODO")
        result = await review_document(f"  {line}  ", checks=["clarity"])
        report = result["checks"][0]["report"]
        self.assertEqual(report["verdict"], "attention")
        self.assertEqual(report["evidence"], f"L1 · …{line[marker_end - 140 : marker_end]}…")

    async def test_date_evidence_keeps_a_date_crossing_the_excerpt_boundary(self):
        line = "x" * 135 + " 04/05/2027"
        result = await review_document(f"Intro\n{line}\nDue 4/5/27", checks=["dates"])
        report = result["checks"][0]["report"]
        self.assertEqual(report["verdict"], "attention")
        self.assertEqual(report["evidence"], f"L2 · …{line[-140:]}\nL3 · Due 4/5/27")

    async def test_date_evidence_shows_first_date_on_five_indented_unicode_lines(self):
        first = "界" * 160 + " 04/05/2027"
        line = f"   {first} and 11/12/27"
        result = await review_document("\n".join([line] * 7), checks=["dates"])
        evidence = result["checks"][0]["report"]["evidence"].splitlines()
        expected = [f"L{number} · …{first[-140:]}…" for number in range(1, 6)]
        self.assertEqual(evidence, [*expected, "+2"])

    async def test_ambiguous_slash_dates_at_line_boundaries(self):
        for line in (
            "1/12/27 opens the exhibit",
            "Booking closes 12/1/2027",
            "Opens on 1/12/27",
            "04/05/2027",
            "04/05/27",
            "1/1/2027",
            "12/12/27",
        ):
            with self.subTest(line=line):
                result = await review_document(f"Intro\n{line}\nEnd", checks=["dates"])
                report = result["checks"][0]["report"]
                self.assertEqual(report["verdict"], "attention")
                self.assertEqual(report["evidence"], f"L2 · {line}")

    async def test_nonambiguous_and_out_of_range_dates_are_not_flagged(self):
        for date in (
            "13/05/27",
            "05/13/2027",
            "00/05/27",
            "05/00/2027",
            "04/05/7",
            "04/05/202",
            "2027-05-04",
            "104/05/27",
            "04/05/20270",
            "12/04/05/2027",
            "04/05/2027/01",
        ):
            with self.subTest(date=date):
                result = await review_document(f"Recorded {date}", checks=["dates"])
                report = result["checks"][0]["report"]
                self.assertEqual(report["verdict"], "pass")

    async def test_link_evidence_shows_late_placeholder_and_short_unicode_link(self):
        line = "x" * 160 + " [Map](#)"
        doc = f"All clear\n{line}\n[Карта]()"
        result = await review_document(doc, checks=["links"])
        report = result["checks"][0]["report"]
        self.assertEqual(report["verdict"], "attention")
        self.assertEqual(report["evidence"], f"L2 · …{line[-140:]}\nL3 · [Карта]()")

    async def test_link_evidence_keeps_first_match_and_five_line_limit(self):
        line = "  " + "界" * 150 + " [First](TODO) " + "y" * 160 + " [Second](#)"
        result = await review_document("\n".join([line] * 6), checks=["links"])
        evidence = result["checks"][0]["report"]["evidence"].splitlines()
        self.assertEqual(len(evidence), 6)
        self.assertEqual(evidence[-1], "+1")
        for number, row in enumerate(evidence[:5], 1):
            self.assertTrue(row.startswith(f"L{number} · …"))
            self.assertTrue(row.endswith("…"))
            self.assertIn("[First](TODO)", row)
            self.assertNotIn("[Second]", row)
            self.assertLessEqual(len(row.split(" · ")[1].strip("…")), 140)

    async def test_link_evidence_keeps_destination_inside_oversized_match(self):
        line = "x" * 160 + "[Map](" + " " * 80 + "https://" + " " * 80 + ")"
        result = await review_document(line, checks=["links"])
        evidence = result["checks"][0]["report"]["evidence"]
        self.assertIn("https://", evidence)
        self.assertLessEqual(len(evidence.split(" · ")[1].strip("…")), 140)


class PlanTests(unittest.IsolatedAsyncioTestCase):
    async def test_named_steps_with_the_same_reviewer_and_question_stay_distinct(self):
        names = ("right", "left")
        steps = [Step(name, "links", "Check URLs") for name in names]
        out = await run_workflow("See [map](#).", steps)

        self.assertEqual(out["stats"]["calls"], 2)
        self.assertEqual(out["stats"]["shared"], 0)
        self.assertEqual(
            [(row["name"], row["status"]) for row in out["checks"]],
            [("right", "accepted"), ("left", "accepted")],
        )
        for name in names:
            events = [entry["event"] for entry in out["trace"] if entry["step"] == name]
            self.assertEqual(events, ["start", "finish"])

    async def test_topology_direct_inputs_only_and_output_order(self):
        seen = {}

        async def record(doc, question):
            seen[doc.item] = [key for key, _ in doc.inputs]
            return Report("result", question, "next", "limit")

        steps = (
            Step("end", "r", "3", ("middle",)),
            Step("middle", "r", "2", ("start",)),
            Step("start", "r", "1"),
            Step("other", "r", "4"),
        )
        out = await run_workflow("text", steps, handlers={"r": record})
        self.assertEqual(seen, {"start": [], "middle": ["start"], "end": ["middle"], "other": []})
        self.assertEqual([c["name"] for c in out["checks"]], [s.name for s in steps])

    async def test_errors_block_dependents_only(self):
        async def worker(doc, question):
            if doc.item == "bad":
                raise RuntimeError("sensitive content")
            return Report("OK", "source", "next", "limit")

        steps = [
            Step("bad", "r", "1"),
            Step("edit", "r", "2", ("bad",)),
            Step("final", "r", "3", ("edit",)),
            Step("independent", "r", "ok"),
        ]
        out = await run_workflow("doc", steps, handlers={"r": worker})
        self.assertEqual(
            [c["status"] for c in out["checks"]],
            ["reviewer_error", "blocked", "blocked", "accepted"],
        )
        self.assertEqual(out["stats"]["calls"], 2)
        self.assertNotIn("sensitive content", json.dumps(out))

    async def test_no_invocations_before_preflight(self):
        worker = AsyncMock()
        for steps in (
            [],
            [Step("x", "r", "ok"), Step("x", "r", "same")],
            [Step("x", "r", "q", ("none",))],
            [Step("x", "r", "q", ("y",)), Step("y", "r", "q", ("x",))],
            [Step("x", "r", "ok"), Step("y", "missing", "q")],
            [Step("x", "r", "ok"), Step("y", "r", "ok"), Step("z", "r", "ok")],
        ):
            with self.assertRaises(ValueError):
                await run_workflow("doc", steps, handlers={"r": worker}, max_calls=2)
        worker.assert_not_called()

    async def test_invalid_plan_rejected(self):
        row = {"name": "x", "question": "q", "reviewer": "r"}
        for data in [
            None,
            [],
            {"steps": []},
            {"steps": [None]},
            {"steps": [row | {"needs": "x"}]},
            {"steps": [row | {"command": "shell"}]},
            {"steps": [row | {"name": "bad name"}]},
        ]:
            with self.assertRaises(ValueError):
                parse_plan(data)

    async def test_local_editor(self):
        report = await run_workflow(
            "04/05/2027", [Step("d", "dates", "dates"), Step("s", "editor", "review", ("d",))]
        )
        self.assertEqual(report["checks"][1]["report"]["verdict"], "attention")
        self.assertIn("Ambiguous date", report["checks"][1]["report"]["evidence"])

    async def test_parallel_branches_do_not_wait_for_unrelated_work(self):
        ready = asyncio.Event()

        async def worker(doc, q):
            if doc.item == "first":
                await asyncio.wait_for(ready.wait(), timeout=2)
            if doc.item == "third":
                ready.set()
            return Report("OK", "source", "next", "limit")

        steps = [
            Step("first", "r", "x"),
            Step("second", "r", "y"),
            Step("third", "r", "z", ("second",)),
        ]
        out = await run_workflow("doc", steps, handlers={"r": worker}, limit=2)
        self.assertEqual(out["stats"]["accepted"], 3)

    async def test_cancel_workflow_stops_active_callbacks(self):
        started, stopped = asyncio.Event(), asyncio.Event()

        async def worker(doc, q):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        task = asyncio.create_task(
            run_workflow("doc", [Step("x", "r", "q")], handlers={"r": worker})
        )
        await asyncio.wait_for(started.wait(), timeout=2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(stopped.is_set())

    async def test_direct_blocker_order_keeps_declared_dependency_order(self):
        async def ok(doc, q):
            return Report("OK", "line 1", "check", "draft")

        async def fail(doc, q):
            raise RuntimeError("boom")

        steps = [
            Step("source", "fail", "check source"),
            Step("links", "fail", "check links"),
            Step("dates", "ok", "check dates"),
            Step("edit", "ok", "edit text", ("source",)),
            Step("summary", "ok", "summarize", ("edit", "dates", "links")),
        ]
        out = await run_workflow("doc", steps, handlers={"ok": ok, "fail": fail})

        self.assertEqual(out["stats"]["calls"], 3)
        checks = {row["name"]: row for row in out["checks"]}
        self.assertEqual(checks["source"]["status"], "reviewer_error")
        self.assertEqual(checks["links"]["status"], "reviewer_error")
        self.assertEqual(checks["dates"]["status"], "accepted")
        self.assertEqual(checks["edit"]["status"], "blocked")
        self.assertEqual(checks["edit"]["blocked_by"], ["source"])
        self.assertEqual(checks["summary"]["status"], "blocked")
        self.assertEqual(checks["summary"]["blocked_by"], ["edit", "links"])

        events = {(event["step"], event["event"]) for event in out["trace"]}
        for blocked_step in ("edit", "summary"):
            self.assertIn((blocked_step, "blocked"), events)
            self.assertNotIn((blocked_step, "start"), events)


class CancelWaiterExampleTests(unittest.TestCase):
    def test_example_cancels_one_waiter_and_keeps_the_other(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "cancel_waiter.py"
        completed = subprocess.run(
            [sys.executable, str(example)], capture_output=True, text=True, check=True
        )
        self.assertEqual(completed.stderr, "")
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "requests": 2,
                "calls": 1,
                "shared": 1,
                "cancelled_waiter": True,
                "surviving_verdict": "pass",
            },
        )


class ReviewCountsExampleTests(unittest.TestCase):
    def run_counts(self, path):
        example = Path(__file__).resolve().parents[1] / "examples" / "review_counts.py"
        return subprocess.run(
            [sys.executable, str(example), str(path)], capture_output=True, text=True
        )

    def test_counts_omit_sentinel_and_reject_invalid(self):
        sentinel = "SENTINEL_SECRET_TEXT"
        report = {
            "schema_version": 1,
            "checks": [
                {
                    "name": sentinel,
                    "status": "accepted",
                    "report": {"verdict": "attention", "evidence": sentinel},
                },
                {"status": "accepted", "report": {"verdict": "pass"}},
                {"status": "blocked"},
                {"status": "timeout"},
            ],
            "stats": {"calls": 3},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            done = self.run_counts(path)
            self.assertEqual(done.returncode, 0)
            self.assertEqual(
                json.loads(done.stdout),
                {
                    "total_steps": 4,
                    "accepted_steps": 2,
                    "attention_findings": 1,
                    "blocked_steps": 1,
                    "other_failures": 1,
                    "callback_count": 3,
                },
            )
            self.assertNotIn(sentinel, done.stdout + done.stderr)
            path.write_text(sentinel, encoding="utf-8")
            bad = self.run_counts(path)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, "")
            self.assertNotIn(sentinel, bad.stderr)

    def test_counts_from_batch_and_blocked_workflow(self):
        batch = asyncio.run(review_document("TODO", checks=["dates", "clarity"]))
        example = Path(__file__).resolve().parents[1] / "examples" / "blocked_review.py"
        workflow = json.loads(subprocess.check_output([sys.executable, str(example)]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            for data, encoding, expected in (
                (batch, "utf-8", (2, 2, 1, 0, 0, 2)),
                (workflow, "utf-16", (3, 1, 0, 1, 1, 2)),
            ):
                path.write_text(json.dumps(data), encoding=encoding)
                result = self.run_counts(path)
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                fields = (
                    "total_steps",
                    "accepted_steps",
                    "attention_findings",
                    "blocked_steps",
                    "other_failures",
                    "callback_count",
                )
                self.assertEqual(
                    json.loads(result.stdout), dict(zip(fields, expected, strict=True))
                )

    def test_malformed_counts_never_print_input(self):
        report = {"schema_version": 1, "checks": [{"status": "timeout"}], "stats": {"calls": 1}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private-name.json"
            for patch in (
                {"schema_version": True},
                {"schema_version": 2},
                {"checks": []},
                {"checks": [{"status": "private-value"}]},
                {"checks": [{"status": "accepted", "report": {}}]},
                {"stats": {"calls": True}},
                {"stats": {"calls": 2}},
            ):
                path.write_text(json.dumps(report | patch), encoding="utf-8")
                result = self.run_counts(path)
                self.assertEqual(
                    (result.returncode, result.stdout, result.stderr),
                    (2, "", "error: invalid report\n"),
                )


class BlockedExampleTests(unittest.TestCase):
    def test_example_emits_a_blocked_summary_without_calling_the_editor(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "blocked_review.py"
        completed = subprocess.run(
            [sys.executable, str(example)], capture_output=True, text=True, check=True
        )
        result = json.loads(completed.stdout)
        self.assertEqual([row["name"] for row in result["checks"]], ["dates", "links", "summary"])
        checks = {row["name"]: row for row in result["checks"]}
        self.assertEqual(checks["dates"]["status"], "accepted")
        self.assertEqual(checks["dates"]["report"]["verdict"], "pass")
        self.assertEqual(checks["links"]["status"], "reviewer_error")
        self.assertEqual(checks["summary"]["status"], "blocked")
        self.assertEqual(checks["summary"]["blocked_by"], ["links"])
        self.assertEqual(result["stats"]["calls"], 2)
        events = [(event["step"], event["event"]) for event in result["trace"]]
        self.assertEqual(
            [entry for entry in events if entry[1] == "start"],
            [("dates", "start"), ("links", "start")],
        )
        self.assertIn(("summary", "blocked"), events)

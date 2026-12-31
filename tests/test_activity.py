import asyncio
import json
import unittest

from agent_coordinator import Report, Step, review_document, run_workflow
from agent_coordinator.benchmark import benchmark


class TraceTests(unittest.IsolatedAsyncioTestCase):
    async def test_captures_parallel_work_and_waits_for_inputs(self):
        started = asyncio.Event()

        async def handler(doc, question):
            if doc.item == "one":
                await asyncio.wait_for(started.wait(), timeout=2)
            elif doc.item == "two":
                started.set()
            return Report("private", "source", "step", "limit")

        steps = [
            Step("one", "reader", "first"),
            Step("two", "reader", "second"),
            Step("end", "reader", "third", ("two", "one")),
        ]
        result = await run_workflow("secret text", steps, handlers={"reader": handler})
        events = result["trace"]
        times = [e["at_us"] for e in events]
        self.assertEqual(times, sorted(times))
        self.assertEqual(
            [e["event"] for e in events], ["start"] * 2 + ["finish"] * 2 + ["start", "finish"]
        )
        self.assertEqual([e["step"] for e in events[-2:]], ["end", "end"])
        self.assertTrue(all(set(e) == {"step", "event", "at_us"} for e in events))
        for value in ("secret text", "private", "third"):
            self.assertNotIn(value, json.dumps(events))

    async def test_timeout_and_blocked_steps_are_distinct(self):
        async def stall(doc, question):
            await asyncio.Event().wait()

        out = await run_workflow(
            "doc",
            [Step("a", "r", "q"), Step("b", "r", "q", ("a",))],
            handlers={"r": stall},
            attempt_timeout=0.01,
        )
        self.assertEqual([r["status"] for r in out["checks"]], ["timeout", "blocked"])
        self.assertEqual(
            [(e["step"], e["event"]) for e in out["trace"]],
            [("a", "start"), ("a", "finish"), ("b", "blocked")],
        )

    async def test_simple_reviews_use_reviewer_id(self):
        result = await review_document("sample", checks=["links", "clarity"], limit=1)
        self.assertEqual([e["step"] for e in result["trace"]], ["links"] * 2 + ["clarity"] * 2)


class BenchmarkTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_and_shared_workloads(self):
        data = await benchmark(2)
        self.assertEqual(data["unit"], "reviewer_calls")
        cases = {s["scenario"]: s for s in data["scenarios"]}
        expected = {"distinct": 24, "pairs": 12, "burst": 6, "sequential": 24}
        self.assertEqual(set(cases), set(expected))
        for name, calls in expected.items():
            row = cases[name]
            self.assertTrue(row["reports_equal"])
            self.assertEqual(row["requests"], 24)
            self.assertEqual(row["baseline_calls"], 24)
            self.assertEqual(row["coordinated_calls"], calls)
            self.assertEqual(row["saved_calls"], 24 - calls)
            self.assertEqual(row["saved_percent"], 100 * (24 - calls) / 24)
        self.assertEqual(data, await benchmark(2))

    async def test_bounds(self):
        for n in (False, 0, 1.2, 101):
            with self.assertRaises(ValueError):
                await benchmark(n)

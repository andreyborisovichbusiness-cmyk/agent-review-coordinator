import asyncio
import unittest
from unittest.mock import AsyncMock

from agent_coordinator import (
    BudgetExceeded,
    CapacityExceeded,
    Coordinator,
    InvalidReport,
    Report,
    Superseded,
    TransientError,
)
from agent_coordinator.demo import run_demo

OK = Report("Open", "Guide", "Check time", "Draft")


class CoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.worker = AsyncMock(return_value=OK)
        self.desk = Coordinator({"a": self.worker, "b": self.worker}, limit=1)
        self.addAsyncCleanup(self.desk.aclose)
        self.desk.assign("guide", 1, "a", "Page one")

    async def test_one_call_for_all_waiters(self):
        first = self.desk.submit("guide", "hours")
        self.desk.assign("guide", 1, "a", "Page one")
        second = self.desk.submit("guide", "hours")
        self.assertEqual(await asyncio.gather(first, second), [OK, OK])
        self.assertEqual(self.desk.stats.shared, 1)
        self.worker.assert_awaited_once()

    async def test_different_sources_and_questions(self):
        self.desk.assign("map", 1, "a", "Page one")
        await asyncio.gather(
            self.desk.submit("guide", "hours"),
            self.desk.submit("guide", "cost"),
            self.desk.submit("map", "hours"),
        )
        self.assertEqual(self.worker.await_count, 3)

    async def test_no_completed_cache(self):
        for _ in range(2):
            self.assertEqual(await self.desk.submit("guide", "hours"), OK)
        self.assertEqual(self.worker.await_count, 2)

    async def test_cancel_one_waiter(self):
        first = self.desk.submit("guide", "hours")
        second = self.desk.submit("guide", "hours")
        first.cancel()
        self.assertEqual(await second, OK)
        self.worker.assert_awaited_once()

    async def test_new_revision_during_work(self):
        async def change(doc, question):
            self.desk.assign("guide", 2, "a", "Page two")
            return OK

        self.worker.side_effect = change
        with self.assertRaises(Superseded):
            await self.desk.submit("guide", "hours")
        self.assertEqual(self.desk.stats.superseded, 1)

    async def test_return_to_original_reviewer(self):
        async def reassign(doc, question):
            self.desk.assign("guide", 1, "b", "Page one")
            self.desk.assign("guide", 1, "a", "Page one")
            return OK

        self.worker.side_effect = reassign
        with self.assertRaises(Superseded):
            await self.desk.submit("guide", "hours")

    async def test_forgotten_assignment_while_callers_await(self):
        started, release = asyncio.Event(), asyncio.Event()
        fresh = Report("Fresh", "Guide", "Check time", "Draft")
        calls = 0

        async def worker(doc, question):
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                await release.wait()
                return OK
            return fresh

        async with Coordinator({"a": worker}, limit=2) as desk:
            desk.assign("guide", 1, "a", "Page one")
            first = desk.submit("guide", "hours")
            second = desk.submit("guide", "hours")
            try:
                await asyncio.wait_for(started.wait(), timeout=5)
                desk.forget("guide")
                desk.assign("guide", 1, "a", "Page one")
                self.assertEqual(
                    await asyncio.wait_for(desk.submit("guide", "hours"), timeout=5), fresh
                )
            finally:
                release.set()
            results = await asyncio.gather(first, second, return_exceptions=True)
            self.assertTrue(all(isinstance(result, Superseded) for result in results))
            stats = desk.stats
            self.assertEqual(
                (stats.requests, stats.calls, stats.shared, stats.superseded), (3, 2, 1, 1)
            )

    async def test_queued_obsolete_request_never_starts(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def wait(doc, question):
            started.set()
            await release.wait()
            return OK

        self.worker.side_effect = wait
        self.desk.assign("map", 1, "a", "Map")
        first = self.desk.submit("map", "route")
        await started.wait()
        queued = self.desk.submit("guide", "hours")
        await asyncio.sleep(0)
        self.assertEqual(self.worker.await_count, 1)
        self.desk.assign("guide", 2, "a", "Page two")
        release.set()
        self.assertEqual(await first, OK)
        with self.assertRaises(Superseded):
            await queued
        self.assertEqual(self.worker.await_count, 1)

    async def test_retry_after_failure(self):
        self.worker.side_effect = [RuntimeError("busy"), OK]
        with self.assertRaises(RuntimeError):
            await self.desk.submit("guide", "hours")
        self.assertEqual(await self.desk.submit("guide", "hours"), OK)
        self.assertEqual(self.worker.await_count, 2)

    async def test_incomplete_or_unstructured_output(self):
        self.worker.return_value = {"action": "send"}
        with self.assertRaises(InvalidReport):
            await self.desk.submit("guide", "hours")
        for value in [" ", None, "a" * 4001]:
            with self.assertRaises(InvalidReport):
                Report("finding", value, "next", "limit")
        with self.assertRaises(InvalidReport):
            Report("finding", "source", "next", "limit", "unknown")

    async def test_reject_inconsistent_inputs(self):
        for reviewer in ("unknown", ("a", "unknown")):
            with self.assertRaises(KeyError):
                self.desk.assign("guide", 2, reviewer, "text")
        with self.assertRaises(ValueError):
            self.desk.assign("guide", 1, "a", "New text")
        self.desk.assign("guide", 2, "a", "New text")
        with self.assertRaises(ValueError):
            self.desk.assign("guide", 1, "a", "Page one")
        with self.assertRaises(ValueError):
            self.desk.submit("guide", " ")

    async def test_cap_allows_joining_but_no_new_tasks(self):
        async with Coordinator({"a": self.worker}, max_pending=1) as desk:
            desk.assign("doc", 1, "a", "text")
            original = desk.submit("doc", "question")
            with self.assertRaises(CapacityExceeded):
                desk.submit("doc", "another")
            joined = desk.submit("doc", "question")
            self.assertEqual(await asyncio.gather(original, joined), [OK, OK])
            self.assertEqual(desk.stats.refused, 1)

    async def test_retry_transient_only(self):
        self.worker.side_effect = [TransientError(), OK, ValueError()]
        async with Coordinator({"a": self.worker}, retries=2, backoff=0) as desk:
            desk.assign("doc", 1, "a", "text")
            self.assertEqual(await desk.submit("doc", "q"), OK)
            with self.assertRaises(ValueError):
                await desk.submit("doc", "other")
            self.assertEqual((desk.stats.calls, desk.stats.retries), (3, 1))

    async def test_budget_includes_retries(self):
        self.worker.side_effect = TransientError()
        async with Coordinator({"a": self.worker}, retries=2, backoff=0, max_calls=1) as desk:
            desk.assign("doc", 1, "a", "text")
            with self.assertRaises(BudgetExceeded):
                await desk.submit("doc", "q")
            self.assertEqual(desk.stats.calls, 1)

    async def test_timeout_and_slot_recovery(self):
        async def slow(doc, question):
            if question == "slow":
                await asyncio.Event().wait()
            return OK

        async with Coordinator({"a": slow}, limit=1, timeout=0.03) as desk:
            desk.assign("doc", 1, "a", "text")
            with self.assertRaises(TimeoutError):
                await desk.submit("doc", "slow")
            self.assertEqual(await desk.submit("doc", "fast"), OK)
            self.assertEqual(desk.stats.active, 0)

    async def test_final_version_before_using_report(self):
        old = self.desk.assignment("guide")
        self.desk.forget("guide")
        self.desk.assign("guide", 1, "a", "Page one")
        self.assertFalse(self.desk.current(old))
        self.assertTrue(self.desk.current(self.desk.assignment("guide")))

    async def test_team_guard(self):
        self.desk.assign("guide", 1, ("a", "b"), "Page one")
        with self.assertRaises(ValueError):
            self.desk.submit("guide", "q")
        with self.assertRaises(KeyError):
            self.desk.submit("guide", "q", reviewer="c")
        first = self.desk.submit("guide", "q", reviewer="a")
        self.desk.assign("guide", 1, ("b", "a"), "Page one")
        second = self.desk.submit("guide", "q", reviewer="b")
        await asyncio.gather(first, second)
        self.assertEqual(self.desk.stats.calls, 2)

    async def test_shutdown(self):
        waiting = self.desk.submit("guide", "hours")
        await self.desk.aclose()
        self.assertTrue(waiting.cancelled())
        with self.assertRaises(RuntimeError):
            self.desk.submit("guide", "hours")

    async def test_peak_and_active(self):
        async def wait(doc, question):
            await asyncio.sleep(0)
            return OK

        async with Coordinator({"a": wait}, limit=2) as desk:
            desk.assign("doc", 1, "a", "text")
            await asyncio.gather(*(desk.submit("doc", str(i)) for i in range(12)))
            self.assertEqual((desk.stats.peak, desk.stats.active), (2, 0))
            desk.stats.calls = 0
            self.assertEqual(desk.stats.calls, 12)

    def test_bad_options(self):
        for opts in (
            dict(limit=0),
            dict(max_calls=False),
            dict(max_pending=-1),
            dict(retries=6),
            dict(timeout=float("nan")),
            dict(backoff=-0.1),
        ):
            with self.assertRaises(ValueError):
                Coordinator({"a": self.worker}, **opts)
        with self.assertRaises(ValueError):
            Coordinator({})
        with self.assertRaises(TypeError):
            Coordinator({"a": None})

    async def test_museum_demo(self):
        demo = await run_demo()
        self.assertEqual(demo["current"], "10:00")
        self.assertEqual(demo["superseded_waiters"], 2)
        stats = demo["stats"]
        self.assertEqual(
            [stats[k] for k in ("requests", "calls", "shared", "accepted", "superseded")],
            [3, 2, 1, 1, 1],
        )

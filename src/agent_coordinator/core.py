"""Single-flight execution with version, ownership and resource boundaries."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from typing import Literal, Self


class Superseded(Exception):
    """The source or assigned team changed during this review."""


class InvalidReport(ValueError):
    """A callback returned a value outside the report contract."""


class BudgetExceeded(Exception):
    """The total invocation budget for this coordinator was spent."""


class CapacityExceeded(Exception):
    """The coordinator cannot admit another unique job."""


class TransientError(Exception):
    """A callback explicitly allows the coordinator to retry this operation."""


@dataclass(frozen=True, slots=True, eq=False)
class Assignment:
    # Each new handoff gets a distinct identity, even after A -> B -> A.
    item: str
    revision: int
    reviewer: str
    excerpt: str
    inputs: tuple[tuple[str, Report], ...] = ()


@dataclass(frozen=True, slots=True)
class Report:
    finding: str
    evidence: str
    next_step: str
    limitation: str
    verdict: Literal["pass", "attention", "info"] = "info"

    def __post_init__(self) -> None:
        for value in (self.finding, self.evidence, self.next_step, self.limitation):
            if not isinstance(value, str) or not value.strip() or len(value) > 4000:
                raise InvalidReport("each report field needs 1 to 4000 characters")
        if self.verdict not in ("pass", "attention", "info"):
            raise InvalidReport("unsupported verdict")


Reviewer = Callable[[Assignment, str], Awaitable[Report]]


@dataclass(slots=True)
class Stats:
    requests: int = 0
    shared: int = 0
    calls: int = 0
    retries: int = 0
    accepted: int = 0
    superseded: int = 0
    failed: int = 0
    refused: int = 0
    cancelled: int = 0
    active: int = 0
    peak: int = 0


def _positive(value: int, name: str) -> None:
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def _text(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonempty text")


class Coordinator:
    """One trusted application owns assignments on a single asyncio event loop."""

    def __init__(
        self,
        reviewers: dict[str, Reviewer],
        limit: int = 2,
        *,
        max_pending: int = 64,
        max_calls: int | None = None,
        timeout: float = 30,
        retries: int = 0,
        backoff: float = 0.25,
    ):
        _positive(limit, "limit")
        _positive(max_pending, "max_pending")
        if max_calls is not None:
            _positive(max_calls, "max_calls")
        if type(retries) is not int or not 0 <= retries <= 5:
            raise ValueError("retries must be between 0 and 5")
        if not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(backoff) or backoff < 0:
            raise ValueError("invalid timeout or backoff")
        if not reviewers:
            raise ValueError("register at least one reviewer")
        for name, handler in reviewers.items():
            _text(name, "reviewer")
            if not callable(handler):
                raise TypeError("reviewer must be callable")
        self._reviewers = dict(reviewers)
        self._slots = asyncio.Semaphore(limit)
        self._max_pending, self._max_calls = max_pending, max_calls
        self._timeout, self._retries, self._backoff = timeout, retries, backoff
        self._current: dict[str, dict[str, Assignment]] = {}
        self._running: dict[tuple[Assignment, str], asyncio.Task[Report]] = {}
        self._stats = Stats()
        self._closed = False
        self._loop: asyncio.AbstractEventLoop | None = None

    @property
    def stats(self) -> Stats:
        """Return a detached snapshot. No prompts or documents are logged."""
        return replace(self._stats)

    def _open(self) -> None:
        if self._closed:
            raise RuntimeError("coordinator closed")
        if self._loop is not None and asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("use one event loop per coordinator")

    def assign(
        self,
        item: str,
        revision: int,
        reviewer: str | Sequence[str],
        excerpt: str,
        *,
        inputs: tuple[tuple[str, Report], ...] = (),
    ) -> None:
        """Replace an assignment atomically. Team membership is part of its identity."""
        self._open()
        _text(item, "item")
        _text(excerpt, "excerpt")
        _positive(revision, "revision")
        if type(inputs) is not tuple or any(
            type(pair) is not tuple
            or len(pair) != 2
            or not isinstance(pair[0], str)
            or type(pair[1]) is not Report
            for pair in inputs
        ):
            raise ValueError("inputs must be immutable named reports")
        team = (reviewer,) if isinstance(reviewer, str) else tuple(reviewer)
        if not team or len(set(team)) != len(team):
            raise ValueError("choose distinct reviewers")
        for name in team:
            if name not in self._reviewers:
                raise KeyError(name)
        previous = self._current.get(item)
        if previous:
            old = next(iter(previous.values()))
            if revision < old.revision:
                raise ValueError("revision would go backwards")
            if revision == old.revision:
                if excerpt != old.excerpt or inputs != old.inputs:
                    raise ValueError("changed inputs require a new revision")
                if previous.keys() == set(team):
                    return
        self._current[item] = {
            name: Assignment(item, revision, name, excerpt, inputs) for name in team
        }

    def forget(self, item: str) -> None:
        """Drop a source and invalidate any pending reviews for its old identity."""
        self._open()
        self._current.pop(item, None)

    def assignment(self, item: str, reviewer: str | None = None) -> Assignment:
        self._open()
        team = self._current[item]
        if reviewer is None:
            if len(team) != 1:
                raise ValueError("specify one of the assigned reviewers")
            return next(iter(team.values()))
        return team[reviewer]

    def current(self, job: Assignment) -> bool:
        """Recheck the original assignment immediately before using a stored result."""
        return self._current.get(job.item, {}).get(job.reviewer) is job

    def submit(
        self, item: str, question: str, *, reviewer: str | None = None
    ) -> asyncio.Future[Report]:
        """Submit immediately. Cancelling one waiter never cancels a shared task."""
        job = self.assignment(item, reviewer)
        _text(question, "question")
        loop = asyncio.get_running_loop()
        self._loop = loop
        key = (job, question)
        task = self._running.get(key)
        stats = self._stats
        stats.requests += 1
        if task is not None and not task.done():
            stats.shared += 1
            return asyncio.shield(task)
        if sum(not running.done() for running in self._running.values()) >= self._max_pending:
            stats.refused += 1
            raise CapacityExceeded("too many pending reviews")
        task = loop.create_task(self._run(job, question))
        self._running[key] = task

        def cleanup(done: asyncio.Task[Report]) -> None:
            if self._running.get(key) is done:
                del self._running[key]
            if done.cancelled():
                stats.cancelled += 1
            else:
                done.exception()

        task.add_done_callback(cleanup)
        return asyncio.shield(task)

    def _check(self, job: Assignment) -> None:
        if not self.current(job):
            raise Superseded(job.item)

    async def _invoke(self, job: Assignment, question: str, attempt: int) -> Report:
        async with self._slots:
            self._check(job)
            stats = self._stats
            if self._max_calls is not None and stats.calls >= self._max_calls:
                raise BudgetExceeded("callback budget exhausted")
            stats.calls += 1
            stats.retries += int(attempt > 0)
            stats.active += 1
            stats.peak = max(stats.peak, stats.active)
            try:
                async with asyncio.timeout(self._timeout) as deadline:
                    report = await self._reviewers[job.reviewer](job, question)
                if deadline.expired():
                    raise TimeoutError("callback exceeded deadline")
            finally:
                stats.active -= 1
                self._check(job)
            if type(report) is not Report:
                raise InvalidReport("expected a Report")
            return report

    async def _run(self, job: Assignment, question: str) -> Report:
        try:
            attempt = 0
            while True:
                try:
                    value = await self._invoke(job, question, attempt)
                    self._stats.accepted += 1
                    return value
                except TransientError:
                    if attempt >= self._retries:
                        raise
                    await asyncio.sleep(self._backoff * 2**attempt)
                    attempt += 1
        except Superseded:
            self._stats.superseded += 1
            raise
        except Exception:
            self._stats.failed += 1
            raise

    async def aclose(self) -> None:
        """Stop admission, cancel remaining tasks and release held inputs."""
        self._closed = True
        tasks = list(self._running.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._running.clear()
        self._current.clear()

    async def __aenter__(self) -> Self:
        self._open()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

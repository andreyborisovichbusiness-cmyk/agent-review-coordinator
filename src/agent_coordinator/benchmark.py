"""Count actual local reviewer calls with and without sharing in flight."""

from __future__ import annotations

import asyncio
from typing import Any

from .core import Assignment, Coordinator, Report
from .reviews import QUESTIONS, local_reviewers

_DOCUMENTS = (
    "Opening on 04/05/2027. See [map](#).",
    "TODO: Confirm the entrance.",
    "Doors open at 10:00. Read [guide](guide.md).",
    "Check the date 03/07/2027 and [address](TODO).",
)


async def _measure(name: str, indices: tuple[int, ...], waves: int, rounds: int) -> dict[str, Any]:
    handlers = local_reviewers()
    jobs = [
        (Assignment(str(i), 1, reviewer, _DOCUMENTS[i]), question)
        for i in indices
        for reviewer, question in QUESTIONS.items()
    ]
    baseline = coordinated = 0
    slots = asyncio.Semaphore(2)

    async def direct(doc: Assignment, question: str) -> Report:
        nonlocal baseline
        async with slots:
            baseline += 1
            return await handlers[doc.reviewer](doc, question)

    async def counted(doc: Assignment, question: str) -> Report:
        nonlocal coordinated
        coordinated += 1
        return await handlers[doc.reviewer](doc, question)

    async with Coordinator(dict.fromkeys(handlers, counted), limit=2) as desk:
        for i in set(indices):
            desk.assign(str(i), 1, tuple(QUESTIONS), _DOCUMENTS[i])
        for _ in range(rounds * waves):
            expected = await asyncio.gather(*(direct(doc, q) for doc, q in jobs))
            # Submit a complete burst before yielding. The next wave starts only
            # after *every* answer is delivered, so no result cache can help.
            actual = await asyncio.gather(
                *(desk.submit(doc.item, q, reviewer=doc.reviewer) for doc, q in jobs)
            )
            if expected != actual:
                raise RuntimeError("coordinated reports differ from baseline")
        stats = desk.stats
    saved = baseline - coordinated
    if stats.requests != baseline or stats.calls != coordinated or stats.shared != saved:
        raise RuntimeError("reviewer counts disagree with coordinator statistics")
    return {
        "scenario": name,
        "requests": stats.requests,
        "baseline_calls": baseline,
        "coordinated_calls": coordinated,
        "saved_calls": saved,
        "saved_percent": round(100 * saved / baseline, 2),
        "reports_equal": True,
    }


async def benchmark(rounds: int = 10) -> dict[str, Any]:
    """Run four deterministic workloads of twelve requests per round without an API."""
    if type(rounds) is not int or not 1 <= rounds <= 100:
        raise ValueError("rounds must be between 1 and 100")
    return {
        "schema_version": 1,
        "provider": "local",
        "unit": "reviewer_calls",
        "rounds": rounds,
        "scenarios": [
            await _measure("distinct", (0, 1, 2, 3), 1, rounds),
            await _measure("pairs", (0, 1, 0, 1), 1, rounds),
            await _measure("burst", (0, 0, 0, 0), 1, rounds),
            await _measure("sequential", (0,), 4, rounds),
        ],
    }

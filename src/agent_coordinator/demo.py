"""Reproducible concurrency example with two simulated reviewers."""

import asyncio
from dataclasses import asdict
from typing import Any

from .core import Assignment, Coordinator, Report, Superseded


async def run_demo() -> dict[str, Any]:
    started, release = asyncio.Event(), asyncio.Event()

    async def first(doc: Assignment, question: str) -> Report:
        started.set()
        await release.wait()
        return Report("09:00", doc.excerpt, "Check the sign", "Draft")

    async def second(doc: Assignment, question: str) -> Report:
        return Report("10:00", doc.excerpt, "Confirm with the editor", "Draft")

    async with Coordinator({"schedule": first, "editor": second}, limit=2) as desk:
        question = "When does the museum open?"
        desk.assign("guide", 1, "schedule", "Doors open at 09:00.")
        old = [desk.submit("guide", question) for _ in range(2)]
        await started.wait()
        desk.assign("guide", 2, "editor", "Doors open at 10:00.")
        answer = await desk.submit("guide", question)
        release.set()
        previous = await asyncio.gather(*old, return_exceptions=True)
        if not all(isinstance(item, Superseded) for item in previous):
            raise RuntimeError("an obsolete answer escaped")
        return {
            "schema_version": 1,
            "scenario": "museum",
            "current": answer.finding,
            "superseded_waiters": len(previous),
            "stats": asdict(desk.stats),
        }

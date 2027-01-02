"""Compare overlapping (shared) and sequential calls in the coordinator.

Run with Python after installing this package:

    python examples/request_overlap.py
"""

import asyncio
import json
from typing import Any

from agent_coordinator import Assignment, Coordinator, Report


async def compare_overlap() -> dict[str, Any]:
    started = asyncio.Event()
    release = asyncio.Event()

    async def reviewer(doc: Assignment, question: str) -> Report:
        if not started.is_set():
            started.set()
            await release.wait()
        return Report(
            "Guide has no broken links.",
            "No placeholder links found in the synthetic document.",
            "No edit needed.",
            "Offline synthetic example only.",
            "pass",
        )

    async with Coordinator({"reader": reviewer}) as desk:
        desk.assign("guide", 1, "reader", "Synthetic Markdown guide.")

        # Phase 1: hold the first request pending while a second caller joins.
        first = desk.submit("guide", "Check links.")
        await started.wait()
        second = desk.submit("guide", "Check links.")
        release.set()
        report_one, report_two = await asyncio.gather(first, second)
        overlap_stats = desk.stats

        # Phase 2: after completion, submitting the same question starts a second call.
        report_three = await desk.submit("guide", "Check links.")
        total_stats = desk.stats

    return {
        "overlapping": {
            "requests": overlap_stats.requests,
            "calls": overlap_stats.calls,
            "shared": overlap_stats.shared,
            "findings_agree": report_one.finding == report_two.finding,
        },
        "sequential": {
            "requests": total_stats.requests,
            "calls": total_stats.calls,
            "shared": total_stats.shared,
            "findings_agree": report_one.finding == report_two.finding == report_three.finding,
        },
    }


def main() -> None:
    print(json.dumps(asyncio.run(compare_overlap())))


if __name__ == "__main__":
    main()

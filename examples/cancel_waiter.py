"""Cancel one waiter for a shared review while the other still gets the report.

Run with Python after installing this package:

    python examples/cancel_waiter.py
"""

import asyncio
import json

from agent_coordinator import Assignment, Coordinator, Report


async def main() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def reviewer(doc: Assignment, question: str) -> Report:
        started.set()
        await release.wait()
        return Report(
            "Guide is clear",
            "Synthetic opening-hours line.",
            "No change needed.",
            "Offline example only.",
            "pass",
        )

    async with Coordinator({"reader": reviewer}) as desk:
        desk.assign("guide", 1, "reader", "Synthetic guide text.")
        first = desk.submit("guide", "Check the guide.")
        second = desk.submit("guide", "Check the guide.")
        await started.wait()
        first.cancel()
        cancelled = False
        try:
            await first
        except asyncio.CancelledError:
            cancelled = True
        release.set()
        report = await second
        stats = desk.stats
    print(
        json.dumps(
            {
                "requests": stats.requests,
                "calls": stats.calls,
                "shared": stats.shared,
                "cancelled_waiter": cancelled,
                "surviving_verdict": report.verdict,
            }
        )
    )


if __name__ == "__main__":
    asyncio.run(main())

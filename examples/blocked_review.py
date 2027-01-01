"""Run a short offline workflow whose summary is blocked by its links review.

Run with Python after installing this package:

    python examples/blocked_review.py > blocked.json
    python -m agent_coordinator studio --open

Then choose **Open report** in Studio and select ``blocked.json``.
"""

import asyncio
import json

from agent_coordinator import Assignment, Report, Step, run_workflow

calls: list[str] = []


async def reader(doc: Assignment, question: str) -> Report:
    calls.append(doc.item)
    if doc.item == "links":
        raise ValueError("Synthetic link check failure")
    return Report(
        "Date looks clear",
        "L1: Opening 2027-05-04.",
        "Confirm the order of day and month.",
        "Checks slash dates only.",
        "pass",
    )


async def editor(doc: Assignment, question: str) -> Report:
    calls.append("editor")
    raise AssertionError("the editor must not run when an input is blocked")


async def main() -> None:
    plan = [
        Step("dates", "reader", "Check the date."),
        Step("links", "reader", "Check the links."),
        Step("summary", "editor", "Summarize both reviews.", needs=("dates", "links")),
    ]
    result = await run_workflow(
        "Opening 2027-05-04. Read the [visitor guide](#) before arrival.",
        plan,
        handlers={"reader": reader, "editor": editor},
    )
    if calls != ["dates", "links"]:
        raise SystemExit(f"expected two reader calls and no editor call, got {calls}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

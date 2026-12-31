"""Bring your own reviewers. Run with Python after installing this package."""

import asyncio
import json

from agent_coordinator import Assignment, Report, Step, run_workflow


async def units(doc: Assignment, question: str) -> Report:
    has_unit = " km" in doc.excerpt
    return Report(
        "Unit present" if has_unit else "Missing km",
        doc.excerpt,
        "Confirm distance",
        "Checks only the km label",
        "pass" if has_unit else "attention",
    )


async def signoff(doc: Assignment, question: str) -> Report:
    source, result = doc.inputs[0]
    return Report(
        "Human sign-off required",
        f"{source} — {result.finding}",
        result.next_step,
        "No action taken",
        result.verdict,
    )


async def main() -> None:
    plan = [
        Step("map", "units", "Are units shown?"),
        Step("handoff", "editor", "Propose the next step.", needs=("map",)),
    ]
    report = await run_workflow(
        "Trail length is 4 km.", plan, handlers={"units": units, "editor": signoff}, max_calls=2
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

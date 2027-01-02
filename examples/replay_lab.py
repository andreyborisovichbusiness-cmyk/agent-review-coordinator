"""Reproduce the four editor decisions in Replay Lab using only local reviewers."""

import asyncio
import json

from agent_coordinator.reviews import local_reviewers
from agent_coordinator.workflow import Step, run_workflow

PLAN = (
    Step("dates", "dates", "Is the date ambiguous?"),
    Step("links", "links", "Are there missing Markdown destinations?"),
    Step("clarity", "clarity", "Are there long sentences or placeholders?"),
    Step("editor", "editor", "Summarize all three reports.", ("dates", "links", "clarity")),
)


async def unavailable(*_):
    # Simulate the failure explicitly, without network requests or real waiting.
    raise TimeoutError("Simulated timeout")


async def example(simulate_timeout, corrected):
    date = "3 April 2027" if corrected else "03/04/2027"
    note = f"The museum opens on {date} at 10:00. [Visit](./visit.md)"
    handlers = local_reviewers()
    if simulate_timeout:
        handlers["links"] = unavailable
    run = await run_workflow(note, PLAN, handlers=handlers, limit=3)
    return {
        "timeout": simulate_timeout,
        "corrected": corrected,
        "document": note,
        "calls": run["stats"]["calls"],
        "checks": [
            {
                "name": item["name"],
                "status": item["status"],
                "verdict": item.get("report", {}).get("verdict"),
                "blocked_by": item.get("blocked_by", []),
            }
            for item in run["checks"]
        ],
    }


async def main():
    cases = [await example(t, c) for t in (True, False) for c in (False, True)]
    print(json.dumps(cases, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

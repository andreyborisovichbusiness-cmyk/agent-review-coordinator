"""Use a CrewAI Flow to hold a Markdown draft for edits before export."""

import asyncio
import json
import os

from agent_coordinator import review_document


async def run(draft: str) -> dict[str, str | int]:
    from crewai.flow.flow import Flow, listen, start

    class ExportFlow(Flow):
        @start()
        async def inspect_draft(self):
            return await review_document(self.state["draft"], checks=["dates", "links"])

        @listen(inspect_draft)
        def decide(self, batch):
            checks = batch["checks"]
            passed = {
                entry["reviewer"]
                for entry in checks
                if entry["status"] == "accepted" and entry["report"]["verdict"] == "pass"
            }
            return {
                "decision": "ready" if passed == {"dates", "links"} else "hold",
                "calls": batch["stats"]["calls"],
            }

    flow = ExportFlow(tracing=False, suppress_flow_events=True)
    return await flow.kickoff_async(inputs={"draft": draft})


async def main() -> None:
    first = await run("Read the [guide](#) on 04/05/2027.")
    second = await run("Read the [guide](guide.md) on 2027-05-04.")
    print(json.dumps([first, second]))
    if [first, second] != [{"decision": "hold", "calls": 2}, {"decision": "ready", "calls": 2}]:
        raise SystemExit("Expected a hold followed by a ready decision")


if __name__ == "__main__":
    os.environ["CREWAI_DISABLE_VERSION_CHECK"] = "true"
    os.environ["CREWAI_TRACING_ENABLED"] = "false"
    os.environ["CREWAI_DISABLE_TELEMETRY"] = os.environ["OTEL_SDK_DISABLED"] = "true"
    asyncio.run(main())

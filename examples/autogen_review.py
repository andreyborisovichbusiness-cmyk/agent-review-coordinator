"""Ignore a late reply when an AutoGen Core agent receives a newer draft."""

import asyncio
import json
from dataclasses import dataclass

from autogen_core import (
    AgentId,
    MessageContext,
    RoutedAgent,
    SingleThreadedAgentRuntime,
    message_handler,
)

from agent_coordinator import Assignment, Coordinator, Report, Superseded
from agent_coordinator.reviews import local_reviewers


@dataclass(frozen=True)
class Draft:
    revision: int
    text: str


@dataclass(frozen=True)
class Reply:
    revision: int
    status: str


class ReviewAgent(RoutedAgent):
    def __init__(self, desk: Coordinator) -> None:
        super().__init__("Check one versioned draft")
        self.desk = desk

    @message_handler
    async def review(self, message: Draft, ctx: MessageContext) -> Reply:
        self.desk.assign("draft", message.revision, "links", message.text)
        try:
            report = await self.desk.submit("draft", "Check Markdown links")
        except Superseded:
            return Reply(message.revision, "superseded")
        return Reply(message.revision, report.verdict)


async def run(first: str, second: str) -> dict[str, int | str]:
    started, release = asyncio.Event(), asyncio.Event()
    check = local_reviewers()["links"]

    async def links(job: Assignment, question: str) -> Report:
        # Simulate a slow first review without relying on sleep durations.
        if job.revision == 1:
            started.set()
            await release.wait()
        return await check(job, question)

    runtime = SingleThreadedAgentRuntime()
    recipient = AgentId("review", "default")
    async with Coordinator({"links": links}, limit=2) as desk:
        await ReviewAgent.register(runtime, "review", lambda: ReviewAgent(desk))
        runtime.start()
        pending = asyncio.create_task(runtime.send_message(Draft(1, first), recipient))
        try:
            async with asyncio.timeout(5):
                await started.wait()
                current = await runtime.send_message(Draft(2, second), recipient)
        finally:
            release.set()
            await runtime.stop_when_idle()
            previous = await pending
        return {
            "previous": previous.status,
            "current": current.status,
            "accepted": desk.stats.accepted,
            "superseded": desk.stats.superseded,
        }


if __name__ == "__main__":
    actual = asyncio.run(run("Read [notes](#).", "Read [notes](notes.md)."))
    print(json.dumps(actual))
    if actual != dict(previous="superseded", current="pass", accepted=1, superseded=1):
        raise SystemExit("Expected only the latest revision to be accepted")

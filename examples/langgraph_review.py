"""Two LangGraph branches can await one pending Markdown review."""

import asyncio
import json
import os
from typing import TypedDict

from agent_coordinator import Assignment, Coordinator, Report
from agent_coordinator.reviews import local_reviewers


class Branches(TypedDict, total=False):
    preview: str
    export: str


async def run(draft: str) -> dict[str, int | str]:
    from langgraph.graph import END, START, StateGraph

    both_submitted = asyncio.Event()
    check = local_reviewers()["links"]

    async def links(job: Assignment, question: str) -> Report:
        # Test fixture only. Hold the check until both nodes have submitted.
        await asyncio.wait_for(both_submitted.wait(), timeout=5)
        return await check(job, question)

    async with Coordinator({"links": links}) as desk:
        desk.assign("draft", 1, "links", draft)

        async def verdict() -> str:
            result = desk.submit("draft", "Are any Markdown destinations missing?")
            if desk.stats.requests == 2:
                both_submitted.set()
            return (await result).verdict

        async def preview(state: Branches) -> Branches:
            return {"preview": await verdict()}

        async def export(state: Branches) -> Branches:
            return {"export": await verdict()}

        graph = StateGraph(Branches)
        graph.add_node("preview_check", preview)
        graph.add_node("export_check", export)
        for node in ("preview_check", "export_check"):
            graph.add_edge(START, node)
            graph.add_edge(node, END)
        result = await graph.compile().ainvoke({})
        stats = desk.stats
        return {
            "preview": result["preview"],
            "export": result["export"],
            "requests": stats.requests,
            "calls": stats.calls,
            "shared": stats.shared,
        }


if __name__ == "__main__":
    os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"
    actual = asyncio.run(run("Read the [source](#)."))
    print(json.dumps(actual))
    if actual != dict(preview="attention", export="attention", requests=2, calls=1, shared=1):
        raise SystemExit("Expected both branches to share one pending check")

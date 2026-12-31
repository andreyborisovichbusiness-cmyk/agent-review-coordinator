"""Run a trusted, declarative plan. No code loading or shell execution."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from graphlib import CycleError, TopologicalSorter
from typing import Any

from .core import Coordinator, Report, Reviewer
from .reviews import _error_code, local_reviewers, validate
from .trace import ExecutionTrace


@dataclass(frozen=True, slots=True)
class Step:
    name: str
    reviewer: str
    question: str
    needs: tuple[str, ...] = ()


def _identifier(name: object) -> bool:
    return isinstance(name, str) and bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", name))


def _order(steps: Sequence[Step]) -> tuple[str, ...]:
    if not 1 <= len(steps) <= 32:
        raise ValueError("use 1 to 32 steps")
    graph: dict[str, tuple[str, ...]] = {}
    for step in steps:
        if (
            not isinstance(step, Step)
            or not _identifier(step.name)
            or not _identifier(step.reviewer)
        ):
            raise ValueError("invalid step or reviewer identifier")
        if step.name in graph:
            raise ValueError("duplicate step name")
        if (
            not isinstance(step.question, str)
            or not step.question.strip()
            or len(step.question) > 2000
        ):
            raise ValueError("invalid question")
        if (
            not isinstance(step.needs, tuple)
            or not all(map(_identifier, step.needs))
            or len(set(step.needs)) != len(step.needs)
        ):
            raise ValueError("invalid dependency list")
        graph[step.name] = step.needs
    if any(n not in graph for parents in graph.values() for n in parents):
        raise ValueError("unknown dependency")
    try:
        return tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("dependency cycle") from exc


def parse_plan(data: object) -> tuple[Step, ...]:
    """Fail closed on unknown fields and incomplete plans."""
    if not isinstance(data, dict) or set(data) != {"steps"} or not isinstance(data["steps"], list):
        raise ValueError("expected an object containing steps")
    steps = []
    for row in data["steps"]:
        if (
            not isinstance(row, dict)
            or not {"name", "reviewer", "question"} <= row.keys()
            or row.keys() - {"name", "reviewer", "question", "needs"}
            or not isinstance(row.get("needs", []), list)
        ):
            raise ValueError("invalid step fields")
        steps.append(
            Step(row["name"], row["reviewer"], row["question"], tuple(row.get("needs", [])))
        )
    _order(steps)
    return tuple(steps)


async def run_workflow(
    text: str,
    steps: Sequence[Step],
    *,
    handlers: dict[str, Reviewer] | None = None,
    language: str = "en",
    limit: int = 2,
    max_calls: int = 32,
    attempt_timeout: float = 30,
    revision: int = 1,
) -> dict[str, Any]:
    """Give each step only its declared inputs. Block dependents of failed reviews."""
    validate(text, None, language)
    steps = tuple(steps)
    order = _order(steps)
    if type(revision) is not int or revision < 1:
        raise ValueError("revision must be a positive integer")
    if len(steps) > max_calls:
        raise ValueError("plan exceeds --max-calls")
    reviewers = local_reviewers(language) if handlers is None else handlers
    if any(s.reviewer not in reviewers for s in steps):
        raise ValueError("unregistered reviewer")
    if handlers is None and any(s.reviewer == "editor" and not s.needs for s in steps):
        raise ValueError("the local editor needs at least one previous review")
    by_name = {s.name: s for s in steps}
    tasks: dict[str, asyncio.Task[Report | None]] = {}
    rows: dict[str, dict[str, Any]] = {}
    trace = ExecutionTrace()
    async with Coordinator(
        trace.track(reviewers, workflow=True), limit, max_calls=max_calls, timeout=attempt_timeout
    ) as desk:

        async def execute(step: Step) -> Report | None:
            row: dict[str, Any] = {
                "name": step.name,
                "reviewer": step.reviewer,
                "needs": list(step.needs),
            }
            rows[step.name] = row
            values = await asyncio.gather(*(tasks[name] for name in step.needs))
            pairs = list(zip(step.needs, values, strict=True))
            blocked = [name for name, result in pairs if result is None]
            if blocked:
                trace.mark(step.name, "blocked")
                row.update(status="blocked", blocked_by=blocked)
                return None
            inputs = tuple((name, report) for name, report in pairs if report is not None)
            desk.assign(step.name, revision, step.reviewer, text, inputs=inputs)
            try:
                result = await desk.submit(step.name, step.question)
            except asyncio.CancelledError:
                task = asyncio.current_task()
                if task is not None and task.cancelling():
                    raise
                row.update(status="cancelled")
                return None
            except Exception as exc:
                row.update(status=_error_code(exc))
                return None
            row.update(status="accepted", report=asdict(result))
            return result

        async with asyncio.TaskGroup() as group:
            for name in order:
                tasks[name] = group.create_task(execute(by_name[name]))
        return {
            "schema_version": 1,
            "revision": revision,
            "checks": [rows[s.name] for s in steps],
            "trace": trace.events,
            "stats": asdict(desk.stats),
        }

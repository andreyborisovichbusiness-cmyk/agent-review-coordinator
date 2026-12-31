"""Local callback boundaries for one batch, with no prompts or model content."""

from time import perf_counter_ns

from .core import Assignment, Report, Reviewer


class ExecutionTrace:
    def __init__(self) -> None:
        self._start = perf_counter_ns()
        self.events: list[dict[str, str | int]] = []

    def mark(self, step: str, event: str) -> None:
        elapsed = (perf_counter_ns() - self._start) // 1000
        self.events.append({"step": step, "event": event, "at_us": elapsed})

    def track(self, handlers: dict[str, Reviewer], *, workflow: bool) -> dict[str, Reviewer]:
        # Inside the concurrency slot. Queuing and waiting for inputs are not work.
        registry = handlers.copy()
        if not all(map(callable, registry.values())):
            raise TypeError("reviewer must be callable")

        async def measured(doc: Assignment, question: str) -> Report:
            step = doc.item if workflow else doc.reviewer
            self.mark(step, "start")
            try:
                return await registry[doc.reviewer](doc, question)
            finally:
                self.mark(step, "finish")

        return dict.fromkeys(registry, measured)

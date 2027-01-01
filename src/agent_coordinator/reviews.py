"""Document checks, pluggable reviewers and a stable JSON-ready result."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from .core import (
    Assignment,
    BudgetExceeded,
    Coordinator,
    InvalidReport,
    Report,
    Reviewer,
    Superseded,
    TransientError,
)
from .trace import ExecutionTrace


class RefusedReport(InvalidReport):
    """The reviewer explicitly declined the request."""


MAX_BYTES = 64_000
_EXCERPT_LENGTH = 140
QUESTIONS = {
    "dates": "Flag numeric dates with ambiguous month and day. Suggest an unambiguous date.",
    "links": "Find empty or placeholder Markdown link destinations. Do not fetch any links.",
    "clarity": "Flag editorial placeholders and sentences longer than 30 words.",
}
# Bounded patterns for plain Markdown, intentionally independent of network access.
_DATE = re.compile(r"(?<![\d/])(?:0?[1-9]|1[0-2])/(?:0?[1-9]|1[0-2])/(?:\d{4}|\d{2})(?![\d/])")
_LINK = re.compile(r"\]\([ \t]{0,80}(?:#|TODO|TBD|https?://)?[ \t]{0,80}\)", re.I)
_MARK = re.compile(r"\b(?:TODO|TBD|FIXME|XXX|УТОЧНИТЬ|ДОПИСАТЬ)\b", re.I)


def validate(text: str, checks: Sequence[str] | None, language: str) -> list[str]:
    if not isinstance(text, str) or not text.strip() or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError(f"expected 1 to {MAX_BYTES} bytes of nonblank UTF-8 text")
    if language not in ("en", "ru"):
        raise ValueError("language must be en or ru")
    selected = list(QUESTIONS if checks is None else checks)
    if (
        not selected
        or len(selected) > len(QUESTIONS)
        or any(not isinstance(c, str) or c not in QUESTIONS for c in selected)
        or len(set(selected)) != len(selected)
    ):
        raise ValueError("choose distinct checks from dates, links, clarity")
    return selected


def local_reviewers(language: str = "en") -> dict[str, Reviewer]:
    ru = language == "ru"
    labels = {
        "dates": (
            "Неоднозначная дата" if ru else "Ambiguous date",
            "Уточните день и месяц. Используйте ГГГГ-ММ-ДД."
            if ru
            else "Confirm the month and day, then use YYYY-MM-DD.",
            "Проверяются только числовые даты с косой чертой."
            if ru
            else "Only slash-separated numeric dates are checked.",
        ),
        "links": (
            "Ссылка без адреса" if ru else "Missing link destination",
            "Замените заглушку адресом." if ru else "Replace the placeholder with a destination.",
            "Проверяются простые ссылки Markdown без перехода по ним."
            if ru
            else "Only simple inline Markdown links are checked. No URL was opened.",
        ),
        "clarity": (
            "Текст требует правки" if ru else "Draft text needs editing",
            "Замените пометки и разделите длинные предложения."
            if ru
            else "Resolve draft markers and split long sentences.",
            "Поиск пометок и предложений длиннее 30 слов."
            if ru
            else "Looks for draft markers and sentences over 30 words.",
        ),
    }

    async def check(doc: Assignment, question: str) -> Report:
        name = doc.reviewer
        finding, step, limitation = labels[name]
        matches: list[str] = []
        lines = doc.excerpt.splitlines()
        for number, line in enumerate(lines, start=1):
            excerpt = line.strip()
            start = 0
            if name == "dates":
                date = _DATE.search(excerpt)
                hit = date is not None
                if date:
                    # Keep the first date visible when it falls beyond the excerpt window.
                    start = min(max(0, date.start()), max(0, date.end() - _EXCERPT_LENGTH))
            elif name == "links":
                link = _LINK.search(excerpt)
                hit = link is not None
                if link:
                    # Shift only far enough to include the first placeholder's closing parenthesis.
                    start = max(0, link.end() - _EXCERPT_LENGTH)
            else:
                hit = bool(_MARK.search(line)) or any(
                    len(s.split()) > 30 for s in re.split(r"[.!?。]+", line)
                )
            if hit:
                end = start + _EXCERPT_LENGTH
                before = "…" if start else ""
                after = "…" if len(excerpt) > end else ""
                matches.append(f"L{number} · {before}{excerpt[start:end]}{after}")
        if matches:
            evidence = "\n".join(matches[:5])
            if len(matches) > 5:
                evidence += f"\n+{len(matches) - 5}"
            return Report(finding, evidence, step, limitation, "attention")
        return Report(
            "Замечаний нет" if ru else "No matches",
            f"Проверено строк — {len(lines)}" if ru else f"Lines checked — {len(lines)}",
            "Проверьте смысл вручную." if ru else "Confirm meaning manually.",
            limitation,
            "pass",
        )

    async def editor(doc: Assignment, question: str) -> Report:
        if not doc.inputs:
            raise InvalidReport("editor requires previous reviews")
        issues = [name for name, result in doc.inputs if result.verdict != "pass"]
        return Report(
            ("Проверок с замечаниями" if ru else "Checks requiring review") + f" — {len(issues)}",
            "\n".join(f"{name} · {r.finding[:140]}" for name, r in doc.inputs)[:4000],
            (("Изучите" if ru else "Inspect") + " " + ", ".join(issues))
            if issues
            else ("Сверьте с оригиналом." if ru else "Confirm against the source."),
            "Только сводка входящих проверок." if ru else "Summary of direct input reports only.",
            "attention" if issues else "pass",
        )

    return {**dict.fromkeys(QUESTIONS, check), "editor": editor}


def _error_code(error: BaseException) -> str:
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, RefusedReport):
        return "refused"
    if isinstance(error, InvalidReport):
        return "invalid_report"
    if isinstance(error, BudgetExceeded):
        return "budget_exhausted"
    if isinstance(error, TransientError):
        return "transient_error"
    if isinstance(error, Superseded):
        return "superseded"
    if isinstance(error, asyncio.CancelledError):
        return "cancelled"
    return "reviewer_error"


async def review_document(
    text: str,
    *,
    checks: Sequence[str] | None = None,
    language: str = "en",
    handlers: dict[str, Reviewer] | None = None,
    revision: int = 1,
    limit: int = 2,
    attempt_timeout: float = 30,
    max_calls: int | None = None,
) -> dict[str, Any]:
    """Run an independent batch. Failures are isolated and never include exception text."""
    names = validate(text, checks, language)
    reviewers = local_reviewers(language) if handlers is None else handlers
    trace = ExecutionTrace()
    async with Coordinator(
        trace.track(reviewers, workflow=False), limit, timeout=attempt_timeout, max_calls=max_calls
    ) as desk:
        desk.assign("document", revision, names, text)
        futures = [desk.submit("document", QUESTIONS[name], reviewer=name) for name in names]
        values = await asyncio.gather(*futures, return_exceptions=True)
        results: list[dict[str, Any]] = []
        for name, value in zip(names, values, strict=True):
            if isinstance(value, BaseException):
                results.append({"reviewer": name, "status": _error_code(value)})
            else:
                results.append({"reviewer": name, "status": "accepted", "report": asdict(value)})
        return {
            "schema_version": 1,
            "revision": revision,
            "checks": results,
            "trace": trace.events,
            "stats": asdict(desk.stats),
        }

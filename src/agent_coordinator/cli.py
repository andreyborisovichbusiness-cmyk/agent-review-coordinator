"""CLI with explicit permission for any provider call."""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import sys
import unicodedata
from pathlib import Path
from typing import Any

from . import __version__
from .benchmark import benchmark
from .core import Reviewer
from .demo import run_demo
from .reviews import MAX_BYTES, QUESTIONS, review_document, validate
from .workflow import _identifier, parse_plan, run_workflow


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-coordinator", description="Coordinate document reviews."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Run the offline handoff scenario (JSON)")
    bench = commands.add_parser("benchmark", help="Compare local reviewer call counts")
    bench.add_argument("--rounds", default=10, type=int, help="Rounds per scenario (1 to 100)")
    bench.add_argument("--json", action="store_true", help="Write machine-readable results")
    studio = commands.add_parser(
        "studio", help="Start a local browser workspace without model calls"
    )
    studio.add_argument("--port", type=int, default=0, help="Local port, default finds a free one")
    studio.add_argument("--lang", choices=["en", "ru"], default="en")
    studio.add_argument("--open", action="store_true", help="Open the URL in the default browser")
    check = commands.add_parser("review", help="Review UTF-8 text or Markdown")
    check.add_argument("file", help="Path to document or - for stdin")
    group = check.add_mutually_exclusive_group()
    group.add_argument(
        "--checks", default=",".join(QUESTIONS), help="dates,links,clarity or a subset"
    )
    group.add_argument("--plan", help="Trusted local JSON plan with named steps and dependencies")
    check.add_argument("--lang", choices=["en", "ru"], default="en")
    check.add_argument("--limit", type=int, default=2, help="Concurrent callbacks")
    check.add_argument(
        "--max-calls", type=int, default=3, help="Reject the whole batch if over this cap"
    )
    check.add_argument("--timeout", type=float, default=45, help="Seconds per callback")
    check.add_argument(
        "--json", action="store_true", help="Write machine-readable results to stdout"
    )
    check.add_argument(
        "--fail-on-attention", action="store_true", help="Return 1 if findings need review"
    )
    check.add_argument("--provider", choices=["local", "openai", "agents"], default="local")
    check.add_argument("--model", help="Explicit model supporting Structured Outputs")
    check.add_argument(
        "--allow-remote",
        action="store_true",
        help="Send text to OpenAI once per selected check. API charges may apply.",
    )
    return parser


def _read(filename: str) -> str:
    if filename == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        path = Path(filename)
        if not path.is_file():
            raise ValueError("input must be a regular file")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"input exceeds {MAX_BYTES} bytes")
    return raw.decode("utf-8-sig")


def _parse_checks(raw: str) -> list[str]:
    entries = [part.strip() for part in raw.split(",")]
    valid = ", ".join(QUESTIONS)
    if any(not entry for entry in entries):
        raise ValueError(f"--checks cannot contain empty entries; choose from {valid}")
    if any(entry not in QUESTIONS for entry in entries):
        raise ValueError(f"unknown check name in --checks; choose from {valid}")
    if len(set(entries)) != len(entries):
        raise ValueError(
            f"duplicate check name in --checks; each check can appear only once ({valid})"
        )
    return entries


async def _batch(args: argparse.Namespace) -> dict[str, Any]:
    remote = args.provider in ("openai", "agents")
    if remote and not (args.allow_remote and args.model and args.model.strip()):
        raise ValueError("OpenAI requires both --allow-remote and --model")
    if not remote and (args.allow_remote or args.model is not None):
        raise ValueError("remote flags require --provider openai or agents")
    if args.limit < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("limit and timeout must be positive")
    text = _read(args.file)
    if args.plan == "-":
        raise ValueError("provide a separate plan file")
    steps = parse_plan(json.loads(_read(args.plan))) if args.plan is not None else ()
    selected = _parse_checks(args.checks)
    checks = validate(text, selected, args.lang)
    if len(steps or checks) > args.max_calls:
        raise ValueError("selected checks exceed --max-calls")
    options: dict[str, Any] = dict(
        language=args.lang,
        limit=args.limit,
        attempt_timeout=args.timeout,
        max_calls=args.max_calls,
    )

    async def execute(handlers: dict[str, Reviewer] | None) -> dict[str, Any]:
        if steps:
            return await run_workflow(text, steps, handlers=handlers, **options)
        return await review_document(text, checks=checks, handlers=handlers, **options)

    if not remote:
        return await execute(None)
    if not os.environ.get("OPENAI_API_KEY", "").strip():
        raise ValueError("set OPENAI_API_KEY in the process environment")
    try:
        from openai import AsyncOpenAI

        if args.provider == "agents":
            from .agents_sdk import agents_reviewers as factory
        else:
            from .provider import openai_reviewers as factory
    except ImportError as exc:
        raise ValueError(f"install the optional {args.provider} extra") from exc
    async with AsyncOpenAI(
        base_url="https://api.openai.com/v1", max_retries=0, timeout=args.timeout
    ) as client:
        names = [s.reviewer for s in steps] if steps else checks
        return await execute(factory(client, args.model, args.lang, names))


def _console(text: str) -> str:
    return "".join(
        c if c == "\n" or unicodedata.category(c) not in {"Cc", "Cf"} else " " for c in text
    )


def _blocked_suffix(check: dict[str, Any]) -> str:
    needs = check.get("needs")
    blockers = check.get("blocked_by")
    if (
        isinstance(needs, list)
        and len(needs) <= 31
        and all(map(_identifier, needs))
        and isinstance(blockers, list)
        and 0 < len(blockers) <= len(needs)
        and all(name in needs for name in blockers)
        and len(set(blockers)) == len(blockers)
    ):
        return f" (blocked by {', '.join(blockers)})"
    return ""


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "studio":
            from .studio import serve

            if not 0 <= args.port <= 65535:
                raise ValueError("port must be between 0 and 65535")
            serve(args.port, args.lang, args.open)
            return 0
        if args.command == "benchmark":
            data = asyncio.run(benchmark(args.rounds))
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                print(f"Local reviewer calls, {args.rounds} rounds. All reports matched.")
                print("Scenario      Direct   Coordinated   Saved   Reduction")
                for row in data["scenarios"]:
                    print(
                        f"{row['scenario']:<12} {row['baseline_calls']:>7} "
                        f"{row['coordinated_calls']:>13} {row['saved_calls']:>7} "
                        f"{row['saved_percent']:>10.1f}%"
                    )
            return 0
        if args.command == "demo":
            print(json.dumps(asyncio.run(run_demo()), indent=2))
            return 0
        result = asyncio.run(_batch(args))
        result["provider"] = args.provider
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=True))
        else:
            for check in result["checks"]:
                report = check.get("report")
                label = report["verdict"] if report else check["status"]
                if not report and label == "blocked":
                    label += _blocked_suffix(check)
                print(f"[{check.get('name', check['reviewer'])}] {label}")
                if report:
                    for key in ("finding", "evidence", "next_step", "limitation"):
                        print(_console(f"  {report[key]}"))
            print(f"Calls — {result['stats']['calls']} / {args.max_calls}")
        if any(c["status"] != "accepted" for c in result["checks"]):
            return 3
        return int(
            args.fail_on_attention
            and any(c["report"]["verdict"] == "attention" for c in result["checks"])
        )
    except (UnicodeError, OSError):
        print("Check the input file, UTF-8 encoding and local port.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Invalid options or document — {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception:
        print("Review failed. Check the provider configuration.", file=sys.stderr)
        return 3

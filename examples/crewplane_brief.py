"""Check a Crewplane change brief locally before change.scope. Python 3.11+."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from agent_coordinator import review_document

TEMPLATES = Path(".crewplane/workflows/example-templates")
SOURCE = Path("src/crewplane/example_templates/example-templates")
BRIEF = Path("sample-inputs/change-review-brief.md")
TASK = (TEMPLATES / "review-existing-change-example.task.md").as_posix()
NODES = ["change.brief", "change.scope", "change.review", "change.verify"]


def read_brief(path: Path) -> str:
    if not path.is_file():
        raise ValueError("Expected a Markdown file")
    with path.open("rb") as stream:
        raw = stream.read(64_001)
    if len(raw) > 64_000:
        raise ValueError("Brief is too large")
    return raw.decode("utf-8-sig")


def template_brief(root: Path, templates: Path) -> Path:
    """Only recognize the stock change.brief node. Custom workflows use --brief."""
    task = read_brief(root / templates / Path(TASK).name).replace("\r\n", "\n")
    front, separator, _ = task.removeprefix("---\n").partition("\n---\n")
    reference = "{{file:" + (TEMPLATES / BRIEF).as_posix() + "}}"
    expected = r'(?m)^  - id: change\.brief\n    mode: input\n    source: "'
    if not separator or not re.search(expected + re.escape(reference) + r'"$', front):
        raise ValueError("Custom brief source")
    return root / templates / BRIEF


async def check_brief(text: str) -> dict:
    """Return line numbers and counts only. Do not copy the report into CI logs."""
    result = await review_document(text, checks=["dates", "links"], max_calls=2)
    if [row.get("reviewer") for row in result["checks"]] != ["dates", "links"]:
        raise RuntimeError("Missing or unexpected check")
    flags = {}
    for row in result["checks"]:
        if row["status"] != "accepted":
            raise RuntimeError("Reviewer did not complete")
        report = row["report"]
        if report["verdict"] == "attention":
            # User text can contain numbers or line labels. Only read the line prefix.
            matches = re.findall(r"^L([0-9]+) · ", report["evidence"], re.MULTILINE)
            flags[row["reviewer"]] = [int(n) for n in matches]
    return {"exit": int(bool(flags)), "flagged_lines": flags, "calls": result["stats"]["calls"]}


async def demo() -> dict:
    brief = "# Review brief\nScope: heading spacing.\n"
    rows = [
        await check_brief(brief + extra)
        for extra in ("", "See [repro](#) by 04/05/2027.", "See [repro](./case.md) by 2027-05-04.")
    ]
    if [r["exit"] for r in rows] != [0, 1, 0] or rows[1]["flagged_lines"] != {
        "dates": [3],
        "links": [3],
    }:
        raise RuntimeError("Unexpected control result")
    return {"demo": dict(zip(("original", "injected", "fixed"), rows, strict=True))}


def _crewplane(root: Path, *args: str) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-X",
            "utf8",
            "-c",
            "from crewplane.cli.app import app; app()",
            *args,
        ],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"Crewplane {args[0]} failed with code {result.returncode}")


def mock_workflow() -> dict:
    """Use only the generated mock profile in a new disposable Crewplane project."""
    if version("crewplane") != "0.4.7":
        raise RuntimeError("Mock mode expects Crewplane 0.4.7")
    import yaml  # Already required by Crewplane.

    with tempfile.TemporaryDirectory(prefix="ac-brief-") as temp:
        root = Path(temp)
        _crewplane(root, "init")
        config = root / ".crewplane/config.yml"
        data = yaml.safe_load(config.read_text(encoding="utf-8"))
        invoker = data["settings"]["integrations"]["invoker"]
        agents = data["agents"]
        if invoker["implementation"] != "mock" or set(agents) != {"mock"}:
            raise RuntimeError("Unexpected starter configuration")
        for name in ("claude", "codex"):
            agents[name] = dict(agents["mock"])
        config.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        check = asyncio.run(check_brief(read_brief(template_brief(root, TEMPLATES))))
        if check["exit"]:
            return check
        _crewplane(root, "validate", TASK)
        _crewplane(root, "run", "--force", "--tasks", TASK)
        outputs = root / ".crewplane/execution-results"
        if not any(
            all((run / f"{n}-result.md").is_file() for n in NODES)
            for run in outputs.iterdir()
            if run.is_dir()
        ):
            raise RuntimeError("Missing mock output")
        return {**check, "crewplane": "0.4.7", "invoker": "mock", "outputs": NODES}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--project", type=Path, help="initialized Crewplane root")
    source.add_argument("--checkout", type=Path, help="Crewplane source checkout")
    source.add_argument("--brief", type=Path, help="explicit Markdown file")
    source.add_argument("--mock", action="store_true", help="run Crewplane 0.4.7 in a temp project")
    args = parser.parse_args()
    try:
        path = args.brief
        if args.project is not None:
            path = template_brief(args.project, TEMPLATES)
        if args.checkout is not None:
            path = template_brief(args.checkout, SOURCE)
        if path is not None:
            result = asyncio.run(check_brief(read_brief(path)))
        elif args.mock:
            result = mock_workflow()
        else:
            result = asyncio.run(demo())
    except ImportError:
        print("Use a Python environment with crewplane==0.4.7 for --mock.", file=sys.stderr)
        return 2
    except (OSError, ValueError):
        print(
            "Check the path or use --brief FILE with 1–64000 bytes of nonblank UTF-8.",
            file=sys.stderr,
        )
        return 2
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (KeyError, subprocess.SubprocessError) as error:
        print("Check failed.", type(error).__name__, file=sys.stderr)
        return 3
    print(json.dumps(result, indent=2))
    return result.get("exit", 0)


if __name__ == "__main__":
    raise SystemExit(main())

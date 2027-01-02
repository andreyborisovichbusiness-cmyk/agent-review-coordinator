"""Review a fixed list of repository documents without printing their content."""

import asyncio
import json
import os
from pathlib import Path

from agent_coordinator import __version__, review_document
from agent_coordinator.reviews import MAX_BYTES


def read_markdown(root: Path, name: str) -> str:
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".md":
        raise ValueError("expected a relative Markdown path")
    target = (root / path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file() or target.suffix.lower() != ".md":
        raise ValueError("expected a Markdown file inside the workspace")
    with target.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("document too large")
    return raw.decode("utf-8-sig")


async def check(root: Path, paths: str) -> int:
    names = list(dict.fromkeys(line.strip() for line in paths.splitlines() if line.strip()))
    if not names:
        print("No Markdown files specified")
        return 2

    counts = {"files": len(names), "calls": 0, "pass": 0, "attention": 0, "incomplete": 0}
    for index, name in enumerate(names, 1):
        try:
            draft = await asyncio.to_thread(read_markdown, root, name)
            batch = await review_document(draft, checks=["links"])
            counts["calls"] += batch["stats"]["calls"]
            row = batch["checks"][0]
            verdict = row["report"]["verdict"] if row["status"] == "accepted" else "incomplete"
        except (OSError, ValueError, RuntimeError):
            verdict = "incomplete"
        if verdict not in ("pass", "attention"):
            verdict = "incomplete"
        counts[verdict] += 1
        if verdict != "pass":
            print(f"File {index} in the configured list needs review ({verdict})")

    print(json.dumps({"agent_review_coordinator": __version__, **counts}))
    if counts["incomplete"]:
        return 2
    return 1 if counts["attention"] else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(check(Path.cwd().resolve(), os.environ.get("REVIEW_PATHS", ""))))

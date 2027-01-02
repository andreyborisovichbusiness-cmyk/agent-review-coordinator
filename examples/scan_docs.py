"""Reproduce the published link check on a GitHub source ZIP, without extracting it."""

import asyncio
import json
import sys
import zipfile
from collections import Counter
from pathlib import PurePosixPath

from agent_coordinator import __version__, review_document
from agent_coordinator.reviews import MAX_BYTES


async def scan(archive: zipfile.ZipFile) -> dict:
    totals = Counter(dict.fromkeys(("files", "pass", "attention", "blank", "oversize", "error"), 0))
    for member in archive.infolist():
        path = PurePosixPath(member.filename)
        if (
            member.is_dir()
            or len(path.parts) < 3
            or path.parts[1] != "docs"
            or path.suffix.lower() != ".md"
            or "node_modules" in path.parts
        ):
            continue
        totals["files"] += 1
        if member.file_size > MAX_BYTES:
            totals["oversize"] += 1
            continue
        try:
            text = archive.read(member).decode("utf-8-sig")
        except UnicodeDecodeError:
            totals["error"] += 1
            continue
        if not text.strip():
            totals["blank"] += 1
            continue
        batch = await review_document(text, checks=["links"])
        row = batch["checks"][0]
        if row["status"] != "accepted":
            totals["error"] += 1
            continue
        totals[row["report"]["verdict"]] += 1
    return {"package": __version__, **totals}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass one GitHub source ZIP file")
    with zipfile.ZipFile(sys.argv[1]) as archive:
        result = asyncio.run(scan(archive))
    print(json.dumps(result))
    if not result["files"] or result["error"]:
        raise SystemExit(2)

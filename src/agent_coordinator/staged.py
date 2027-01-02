"""Review inline link placeholders in Markdown blobs from the Git index."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from collections import defaultdict
from collections.abc import Sequence

from .reviews import MAX_BYTES, review_document


def _git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={
            **os.environ,
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_LITERAL_PATHSPECS": "1",
        },
    ).stdout


def _entries(paths: Sequence[str]) -> list[tuple[bytes, bytes, bytes]]:
    if _git("rev-parse", "--show-prefix") != b"\n":
        raise ValueError("run from the repository root")
    if _git("ls-files", "--unmerged", "-z"):
        raise ValueError("resolve index conflicts before reviewing")
    entries = []
    if paths:
        # A runner may select a subset, including unchanged files for --all-files.
        raw = _git("ls-files", "--stage", "-z", "--", *paths)
        for record in raw.split(b"\0")[:-1]:
            header, path = record.split(b"\t", 1)
            mode, oid, _ = header.split()
            entries.append((mode, oid, path))
    else:
        raw = _git(
            "diff",
            "--cached",
            "--raw",
            "--no-abbrev",
            "--no-renames",
            "--no-ext-diff",
            "--no-textconv",
            "--diff-filter=AMT",
            "-z",
        )
        records = iter(raw.split(b"\0")[:-1])
        for header, path in zip(records, records, strict=True):
            _, mode, _, oid, _ = header.split()
            entries.append((mode, oid, path))
    return entries


def _review(oid: str) -> str:
    size = int(_git("cat-file", "-s", oid))
    if size > MAX_BYTES:
        raise ValueError("oversized document")
    text = _git("cat-file", "blob", oid).decode("utf-8-sig")
    result = asyncio.run(review_document(text, checks=["links"]))["checks"][0]
    if result["status"] != "accepted":
        raise RuntimeError("local review failed")
    report = result["report"]
    if report["verdict"] == "pass":
        return ""
    # Show the first location but never the staged document or an excerpt.
    location = report["evidence"].split(" ", 1)[0]
    return f"{location} missing or placeholder link destination"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="optional index paths relative to the repo root")
    paths = parser.parse_args(argv).paths
    try:
        entries = _entries(paths)
    except ValueError as exc:
        print(f"Cannot read index ({exc})", file=sys.stderr)
        return 2
    except (OSError, subprocess.CalledProcessError):
        print("Cannot read Git index", file=sys.stderr)
        return 2

    blobs: dict[str, list[str]] = defaultdict(list)
    for mode, oid, path in entries:
        if mode in (b"100644", b"100755") and path.lower().endswith((b".md", b".markdown")):
            blobs[oid.decode("ascii")].append(repr(os.fsdecode(path)))

    status = 0
    for revision, names in blobs.items():
        try:
            message = _review(revision)
        except ValueError:
            message = f"expected nonblank UTF-8 Markdown up to {MAX_BYTES} bytes"
            status = 2
        except (OSError, subprocess.CalledProcessError, RuntimeError):
            message = "cannot read or review the staged blob"
            status = 2
        if message:
            status = max(status, 1)
            for name in names:
                print(f"{name} {message}", file=sys.stderr)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

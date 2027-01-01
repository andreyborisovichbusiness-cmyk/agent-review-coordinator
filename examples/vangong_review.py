"""Coordinate VanGong ArtifactOut revisions without saving a manuscript."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from agent_coordinator import Assignment, Coordinator, Report, Superseded


@dataclass(frozen=True)
class Snapshot:
    project: str
    artifact: str
    version: int
    body: str = field(repr=False)

    @classmethod
    def from_wire(cls, data: dict) -> Snapshot:
        """Read the fields from ArtifactOut.model_dump(by_alias=True)."""
        if not isinstance(data, dict) or data.get("deletedAt") is not None:
            raise ValueError("Expected a live artifact")
        parts = [data.get(k) for k in ("projectId", "id", "bodyMarkdown")]
        if not all(isinstance(s, str) and s.strip() for s in parts):
            raise ValueError("Missing or blank field")
        version = data.get("version")
        if type(version) is not int or version < 1:
            raise ValueError("Expected a positive version")
        return cls(parts[0], parts[1], version, parts[2])

    @property
    def key(self) -> str:
        # Distinguish identical artifact IDs across projects, including IDs with separators.
        return json.dumps([self.project, self.artifact])

    def observe(self, desk: Coordinator) -> None:
        """Call on each committed version, even if nobody requests another review."""
        desk.assign(self.key, self.version, "reader", self.body)


def expected_version(desk: Coordinator, job: Assignment, latest: Snapshot) -> int:
    """Check again immediately before handing a suggestion to the host."""
    if (
        not desk.current(job)
        or job.item != latest.key
        or job.revision != latest.version
        or job.excerpt != latest.body
    ):
        raise Superseded("Review is no longer current")
    return job.revision


async def replay(before: Snapshot, after: Snapshot) -> dict:
    if before.key != after.key or after.version <= before.version:
        raise ValueError("Use increasing versions of a single artifact")
    started, release = asyncio.Event(), asyncio.Event()

    async def reader(job: Assignment, question: str) -> Report:
        if job.revision == before.version:
            started.set()
            await release.wait()
        verdict = "attention" if "TODO" in job.excerpt else "pass"
        return Report("Local check", "TODO scan", "Ask the author", "Synthetic reader", verdict)

    async with Coordinator({"reader": reader}, limit=2, max_calls=2) as desk:
        question = "Are there TODO markers?"
        before.observe(desk)
        old = [desk.submit(before.key, question) for _ in range(2)]
        await asyncio.wait_for(started.wait(), timeout=5)
        after.observe(desk)
        job = desk.assignment(after.key)
        current = await desk.submit(after.key, question)
        release.set()
        late = await asyncio.gather(*old, return_exceptions=True)
        rejected = sum(isinstance(value, Superseded) for value in late)
        guard = expected_version(desk, job, after)
        if rejected != 2 or desk.stats.calls != 2 or desk.stats.shared != 1:
            raise RuntimeError("Unexpected revision handling")
        return {
            "requests": desk.stats.requests,
            "calls": desk.stats.calls,
            "shared": desk.stats.shared,
            "superseded_waiters": rejected,
            "verdict": current.verdict,
            "expectedVersion": guard,
        }


def simulate_api(api_dir: Path) -> dict:
    """Exercise the host models and version predicate in an isolated in-memory table."""
    from sqlalchemy import update
    from sqlmodel import Session, create_engine

    if not all((api_dir / "app" / f).is_file() for f in ("models.py", "schemas.py")):
        raise ValueError("Expected services/api")
    # Explicit opt-in. Import only from a trusted checkout in the host's environment.
    sys.path.insert(0, str(api_dir.resolve()))
    try:
        from app.models import Artifact
        from app.schemas import ArtifactOut, PatchArtifactIn
    finally:
        sys.path.pop(0)

    def capture(row):
        return Snapshot.from_wire(ArtifactOut.model_validate(row).model_dump(by_alias=True))

    engine = create_engine("sqlite:///:memory:")
    try:
        Artifact.__table__.create(engine)
        with Session(engine) as session:
            row = Artifact(
                project_id="sample",
                id="a",
                type="manuscript",
                title="Example",
                body_markdown="TODO",
                version=1,
            )
            session.add(row)
            session.commit()
            before = capture(row)
            row.body_markdown, row.version = "Author edit", 2
            session.commit()
            after = capture(row)
            result = asyncio.run(replay(before, after))
            proposal = PatchArtifactIn(expectedVersion=result["expectedVersion"])
            # Another edit lands after the reader finishes and before the save.
            row.body_markdown, row.version = "Third revision", 3
            session.commit()
            stale = session.execute(
                update(Artifact)
                .where(
                    Artifact.project_id == after.project,
                    Artifact.id == after.artifact,
                    Artifact.version == proposal.expected_version,
                )
                .values(body_markdown="Stale suggestion")
            )
            session.refresh(row)
            if stale.rowcount != 0 or row.version != 3 or row.body_markdown != "Third revision":
                raise RuntimeError("A stale proposal changed the newer draft")
            return {**result, "stale_rows_updated": stale.rowcount, "stored_version": row.version}
    finally:
        engine.dispose()


def read_snapshot(path: Path) -> Snapshot:
    if not path.is_file():
        raise ValueError("Expected a JSON file")
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Snapshot too large")
    return Snapshot.from_wire(json.loads(raw.decode("utf-8-sig")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshots", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    source.add_argument("--api-models", type=Path, help="trusted VanGong services/api directory")
    args = parser.parse_args()
    try:
        if args.api_models is not None:
            result = simulate_api(args.api_models)
        elif args.snapshots:
            result = asyncio.run(replay(*(read_snapshot(p) for p in args.snapshots)))
        else:
            result = asyncio.run(
                replay(
                    Snapshot("example", "draft", 1, "TODO"),
                    Snapshot("example", "draft", 2, "Author edit"),
                )
            )
    except ImportError:
        print("Use the VanGong API environment for --api-models.", file=sys.stderr)
        return 2
    except (OSError, ValueError, RecursionError):
        print(
            "Check the API path or provide two valid, increasing ArtifactOut versions.",
            file=sys.stderr,
        )
        return 2
    except (RuntimeError, Superseded) as error:
        print("Replay failed.", type(error).__name__, file=sys.stderr)
        return 3
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

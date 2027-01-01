import asyncio
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from agent_coordinator import Coordinator, Report, Superseded
from examples.vangong_review import Snapshot, expected_version, main, replay


def wire(**changes):
    return {"projectId": "p", "id": "a", "version": 1, "bodyMarkdown": "private", **changes}


class SnapshotTests(unittest.TestCase):
    def test_validate_api_fields(self):
        for fields in (
            {"version": True},
            {"version": "2"},
            {"version": 0},
            {"id": ""},
            {"bodyMarkdown": None},
            {"deletedAt": "2026-01-01"},
            {"projectId": 2},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                Snapshot.from_wire(wire(**fields))
        self.assertNotIn("private", repr(Snapshot.from_wire(wire())))

    def test_project_and_artifact_pair_is_unambiguous(self):
        left = Snapshot.from_wire(wire(projectId="p:q", id="a"))
        right = Snapshot.from_wire(wire(projectId="p", id="q:a"))
        self.assertNotEqual(left.key, right.key)

    def test_snapshot_cli_does_not_log_source_or_write_files(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = [Path(temp) / name for name in ("before.json", "after.json")]
            for index, file in enumerate(paths):
                file.write_text(
                    json.dumps(wire(version=7 + index, bodyMarkdown="private稿" + str(index))),
                    encoding="utf-8-sig",
                )
            original = [p.read_bytes() for p in paths]
            out, err = io.StringIO(), io.StringIO()
            args = ["review", "--snapshots", *map(str, paths)]
            with patch.object(sys, "argv", args), redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(), 0)
                self.assertEqual(json.loads(out.getvalue())["expectedVersion"], 8)
                paths[1].write_bytes(b"private malformed JSON")
                self.assertEqual(main(), 2)
            self.assertNotIn("private", out.getvalue() + err.getvalue())
            self.assertEqual(paths[0].read_bytes(), original[0])
            self.assertEqual(set(Path(temp).iterdir()), set(paths))


class ReplayTests(unittest.IsolatedAsyncioTestCase):
    async def test_old_callers_share_work_and_both_receive_superseded(self):
        first = Snapshot.from_wire(wire())
        second = Snapshot.from_wire(wire(version=5, bodyMarkdown="稿 TODO"))
        result = await asyncio.wait_for(replay(first, second), 5)
        self.assertEqual(
            result,
            {
                "requests": 3,
                "calls": 2,
                "shared": 1,
                "superseded_waiters": 2,
                "expectedVersion": 5,
                "verdict": "attention",
            },
        )

    async def test_wrong_targets_and_out_of_order_snapshots(self):
        first = Snapshot.from_wire(wire(version=2))
        for data in (
            wire(),
            wire(version=2),
            wire(projectId="q", version=3),
            wire(id="b", version=4),
        ):
            with self.assertRaises(ValueError):
                await replay(first, Snapshot.from_wire(data))

    async def test_guard_after_delivery_and_after_forget(self):
        async def reader(job, question):
            return Report("review", "sample", "ask", "local")

        original = Snapshot.from_wire(wire())
        async with Coordinator({"reader": reader}) as desk:
            original.observe(desk)
            job = desk.assignment(original.key)
            await desk.submit(original.key, "Check")
            self.assertEqual(expected_version(desk, job, original), 1)
            for data in (wire(version=2), wire(id="other"), wire(bodyMarkdown="changed")):
                with self.assertRaises(Superseded):
                    expected_version(desk, job, Snapshot.from_wire(data))
            desk.forget(original.key)
            original.observe(desk)
            with self.assertRaises(Superseded):
                expected_version(desk, job, original)

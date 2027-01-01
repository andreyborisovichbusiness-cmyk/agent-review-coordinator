import asyncio
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, patch

from examples import crewplane_brief as brief


def invoke(*args):
    out, err = io.StringIO(), io.StringIO()
    with (
        patch.object(sys, "argv", ["brief", *map(str, args)]),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        code = brief.main()
    return code, out.getvalue(), err.getvalue()


class BriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_controls(self):
        controls = json.loads(invoke()[1])["demo"]
        self.assertEqual([row["exit"] for row in controls.values()], [0, 1, 0])
        self.assertEqual(controls["injected"]["flagged_lines"], {"dates": [3], "links": [3]})

    def test_initialized_and_checkout_read_their_own_input(self):
        for option, folder in (("--project", brief.TEMPLATES), ("--checkout", brief.SOURCE)):
            with self.subTest(option=option):
                file = self.root / folder / brief.BRIEF
                file.parent.mkdir(parents=True)
                file.write_bytes(b"\xef\xbb\xbfHeading\r\n\r\n[private](#)\r\n04/05/27")
                task = self.root / folder / Path(brief.TASK).name
                task.write_bytes(
                    b"---\r\nnodes:\r\n"
                    b"  - id: change.brief\r\n    mode: input\r\n    source: "
                    b'"{{file:.crewplane/workflows/example-templates/sample-inputs/change-review-brief.md}}"\r\n'
                    b"---\r\n"
                )
                original = file.read_bytes()
                code, out, err = invoke(option, self.root)
                self.assertEqual((code, err), (1, ""))
                self.assertEqual(json.loads(out)["flagged_lines"], {"dates": [4], "links": [3]})
                self.assertNotIn("private", out)
                self.assertEqual(file.read_bytes(), original)
                task.write_text("custom workflow", encoding="utf-8")
                self.assertEqual(invoke(option, self.root)[0], 2)
                self.assertEqual(invoke("--brief", file)[0], 1)

    def test_reject_missing_invalid_or_oversized_input(self):
        file = self.root / "sample.md"
        self.assertEqual(invoke("--brief", file)[0], 2)
        for data in (b"", b"  ", b"\xff", b"x" * 64001):
            file.write_bytes(data)
            self.assertEqual(invoke("--brief", file)[0], 2)
        file.write_bytes(b"x" * 64000)
        self.assertEqual(invoke("--brief", file)[0], 0)

    def test_flags_are_limited_and_hide_document(self):
        result = asyncio.run(brief.check_brief("[private](#)\n" * 8))
        self.assertEqual(result["flagged_lines"], {"links": [1, 2, 3, 4, 5]})
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["calls"], 2)

    def test_incomplete_review_never_passes(self):
        broken = {
            "checks": [
                {"reviewer": "dates", "status": "reviewer_error"},
                {"reviewer": "links", "status": "accepted"},
            ]
        }
        with patch.object(brief, "review_document", AsyncMock(return_value=broken)):
            self.assertEqual(invoke()[0], 3)

    def test_user_brief_never_starts_crewplane(self):
        file = self.root / "note.md"
        file.write_text("Ready on 2027-05-04.", encoding="utf-8")
        with patch.object(brief, "_crewplane") as command:
            self.assertEqual(invoke("--brief", file)[0], 0)
            command.assert_not_called()

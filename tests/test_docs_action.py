import contextlib
import io
import json
import runpy
import tempfile
import unittest
from pathlib import Path

check = runpy.run_path(str(Path(__file__).resolve().parents[1] / "action" / "check.py"))["check"]


class DocumentationCheckTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / "ok.md").write_text("See [map](map.md)", encoding="utf-8-sig")
        (self.root / "draft notes.md").write_text("private text [map](#)", encoding="utf-8")

    async def review(self, paths, expected):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(await check(self.root, paths), expected)
        self.assertNotIn("private text", output.getvalue())
        return output.getvalue().splitlines()

    async def test_passes_and_counts_unique_paths(self):
        lines = await self.review("ok.md\r\n\nok.md", 0)
        data = json.loads(lines[-1])
        self.assertEqual((data["files"], data["calls"], data["pass"]), (1, 1, 1))

    async def test_placeholder_is_reported_by_index(self):
        lines = await self.review("ok.md\ndraft notes.md", 1)
        self.assertIn("File 2", lines[0])
        self.assertEqual(json.loads(lines[-1])["attention"], 1)

    async def test_incomplete_takes_priority_over_findings(self):
        (self.root / "huge.md").write_bytes(b"x" * 64001)
        (self.root / "bad.md").write_bytes(b"\xff")
        paths = "draft notes.md\nmissing.md\n../ok.md\nbad.md\nhuge.md\nfile.txt"
        lines = await self.review(paths, 2)
        data = json.loads(lines[-1])
        self.assertEqual((data["attention"], data["incomplete"]), (1, 5))
        await self.review("  \n", 2)

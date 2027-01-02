import io
import runpy
import unittest
import zipfile
from pathlib import Path

scan = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples/scan_docs.py"))["scan"]


class DocumentationSnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def test_counts_only_in_scope_docs_and_separates_skips(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for name, body in {
                "docs/index.md": b"\xef\xbb\xbfRead [details](guide.md)",
                "docs/inside/guide.MD": "[guide](TODO)\n[reference](#)",
                "docs/blank.md": "   ",
                "docs/large.md": "x" * 64001,
                "docs/invalid.md": b"\xff",
                "README.md": "out of scope",
                "docs/node_modules/pkg/README.md": "vendored",
                "docs/guide.txt": "plain text",
            }.items():
                archive.writestr("source/" + name, body)
        with zipfile.ZipFile(buf) as archive:
            result = await scan(archive)
        self.assertTrue(result.pop("package"))
        self.assertEqual(
            result,
            {"files": 5, "pass": 1, "attention": 1, "blank": 1, "oversize": 1, "error": 1},
        )

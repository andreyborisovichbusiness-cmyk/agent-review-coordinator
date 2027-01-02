"""Run against a disposable index, including on an unborn branch."""

import io
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import chdir, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from agent_coordinator import staged


@unittest.skipUnless(shutil.which("git"), "requires Git")
class TestStaged(unittest.TestCase):
    def setUp(self):
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            if key in os.environ:
                self.skipTest("an external Git index is active")
        # Do not inherit a developer's hooks, signing or command-line config.
        config = {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "0",
        }
        self.enterContext(patch.dict(os.environ, config))
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args):
        return subprocess.check_output(["git", *args])

    def add(self, name, data):
        Path(name).write_bytes(data)
        self.git("add", "--", name)

    def check(self, *args):
        log = io.StringIO()
        with redirect_stderr(log):
            code = staged.main(list(args))
        return code, log.getvalue()

    def commit(self):
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@localhost",
            "-c",
            "commit.gpgSign=false",
            "-c",
            "core.hooksPath=.unused-hooks",
            "commit",
            "-qm",
            "test",
        )

    def test_partial_stage_keeps_both_versions_private_and_intact(self):
        self.add("two words.MD", b"private\n[docs](TODO)\n")
        file = Path("two words.MD")
        file.write_bytes(b"[docs](guide.md)")
        code, message = self.check()
        self.assertEqual(code, 1)
        self.assertIn("two words.MD", message)
        self.assertIn("L2", message)
        self.assertNotIn("private", message)
        self.assertNotIn("[docs]", message)
        self.assertEqual(self.git("show", ":two words.MD"), b"private\n[docs](TODO)\n")
        self.assertEqual(file.read_bytes(), b"[docs](guide.md)")
        self.git("add", "--", file.name)
        file.write_bytes(b"[draft]()")
        self.assertEqual(self.check(), (0, ""))

    def test_only_one_review_per_distinct_blob(self):
        for name in ("-draft.md", "doc.markdown", "ignored.txt"):
            self.add(name, b"[docs](#)")
        self.add("real.md", b"[docs](#section)")
        with patch.object(staged, "_review", wraps=staged._review) as review:
            code, message = self.check()
        self.assertEqual((code, review.call_count), (1, 2))
        self.assertIn("-draft.md", message)
        self.assertIn("doc.markdown", message)
        self.assertNotIn("ignored.txt", message)
        self.assertEqual(self.check("--", "real.md"), (0, ""))
        self.assertEqual(self.check("--", "-draft.md")[0], 1)

    def test_renamed_deleted_and_unchanged_files(self):
        self.add("old.txt", b"[unfinished]()")
        self.add("stays.md", b"[unfinished]()")
        self.commit()
        self.assertEqual(self.check(), (0, ""))
        self.assertEqual(self.check("--", "stays.md")[0], 1)
        self.git("mv", "old.txt", "new.md")
        self.assertEqual(self.check()[0], 1)
        self.git("rm", "-q", "--cached", "new.md")
        self.git("rm", "-q", "stays.md")
        self.assertEqual(self.check(), (0, ""))

    def test_symlink_blob_is_ignored(self):
        oid = (
            subprocess.check_output(["git", "hash-object", "-w", "--stdin"], input=b"[link]()")
            .strip()
            .decode()
        )
        self.git("update-index", "--add", "--cacheinfo", f"120000,{oid},link.md")
        self.assertEqual(self.check(), (0, ""))

    def test_input_errors_win_over_findings(self):
        self.add("a.md", b"[bad](TBD)")
        for data in (b"", b"\xff", b" " * 7, b"x" * (staged.MAX_BYTES + 1)):
            with self.subTest(length=len(data)):
                self.add("b.md", data)
                self.assertEqual(self.check()[0], 2)

    def test_fails_closed_without_git(self):
        with patch.object(staged, "_git", side_effect=FileNotFoundError):
            self.assertEqual(self.check()[0], 2)

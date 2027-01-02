import contextlib
import io
import json
import runpy
import unittest
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/request_overlap.py"
namespace = runpy.run_path(str(EXAMPLE))
compare_overlap = namespace["compare_overlap"]
main = namespace["main"]


class RequestOverlapExampleTests(unittest.IsolatedAsyncioTestCase):
    async def test_overlapping_shares_one_call_and_sequential_starts_a_second(self):
        result = await compare_overlap()
        self.assertEqual(
            result,
            {
                "overlapping": {
                    "requests": 2,
                    "calls": 1,
                    "shared": 1,
                    "findings_agree": True,
                },
                "sequential": {
                    "requests": 3,
                    "calls": 2,
                    "shared": 1,
                    "findings_agree": True,
                },
            },
        )

    def test_cli_script_prints_json_phase_counts(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main()
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["overlapping"]["calls"], 1)
        self.assertEqual(parsed["sequential"]["calls"], 2)
        self.assertTrue(parsed["overlapping"]["findings_agree"])
        self.assertTrue(parsed["sequential"]["findings_agree"])

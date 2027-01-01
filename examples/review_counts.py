"""Print shareable counts from a saved review report, without any free text.

Offline, standard library only:

    python examples/review_counts.py path/to/report.json

The output is a single JSON object built from an explicit allowlist:
total_steps = accepted_steps + blocked_steps + other_failures, and
attention_findings counts accepted steps whose verdict is "attention".
Counts cannot be replayed as a full report.
"""

import json
import sys
from pathlib import Path

FAILURES = {
    "budget_exhausted",
    "cancelled",
    "invalid_report",
    "refused",
    "reviewer_error",
    "superseded",
    "timeout",
    "transient_error",
}


def counts(data):
    if (
        not isinstance(data, dict)
        or type(data.get("schema_version")) is not int
        or data["schema_version"] != 1
    ):
        raise ValueError
    checks = data.get("checks")
    stats = data.get("stats")
    if not isinstance(checks, list) or not 1 <= len(checks) <= 32 or not isinstance(stats, dict):
        raise ValueError
    calls = stats.get("calls")
    if type(calls) is not int or calls < 0:
        raise ValueError
    accepted = attention = blocked = 0
    for row in checks:
        if not isinstance(row, dict) or not isinstance(row.get("status"), str):
            raise ValueError
        if row["status"] == "accepted":
            report = row.get("report")
            if not isinstance(report, dict) or report.get("verdict") not in (
                "pass",
                "attention",
                "info",
            ):
                raise ValueError
            accepted += 1
            if report.get("verdict") == "attention":
                attention += 1
        elif row["status"] == "blocked":
            blocked += 1
        elif row["status"] not in FAILURES:
            raise ValueError
    total = len(checks)
    if not accepted <= calls <= total - blocked:
        raise ValueError
    return {
        "total_steps": total,
        "accepted_steps": accepted,
        "attention_findings": attention,
        "blocked_steps": blocked,
        "other_failures": total - accepted - blocked,
        "callback_count": calls,
    }


def main(argv):
    if len(argv) != 2:
        print("error: invalid report", file=sys.stderr)
        return 2
    try:
        # json.loads detects the BOM from Windows PowerShell redirection.
        data = json.loads(Path(argv[1]).read_bytes())
        result = counts(data)
    except (OSError, ValueError, RecursionError):
        print("error: invalid report", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

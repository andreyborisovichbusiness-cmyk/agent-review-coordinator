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


def counts(data):
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError
    checks = data.get("checks")
    stats = data.get("stats")
    if not isinstance(checks, list) or not isinstance(stats, dict):
        raise ValueError
    calls = stats.get("calls")
    if not isinstance(calls, int) or isinstance(calls, bool) or calls < 0:
        raise ValueError
    accepted = attention = blocked = 0
    for row in checks:
        if not isinstance(row, dict) or not isinstance(row.get("status"), str):
            raise ValueError
        if row["status"] == "accepted":
            report = row.get("report")
            if not isinstance(report, dict):
                raise ValueError
            accepted += 1
            if report.get("verdict") == "attention":
                attention += 1
        elif row["status"] == "blocked":
            blocked += 1
    total = len(checks)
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
        data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        result = counts(data)
    except (OSError, UnicodeDecodeError, ValueError):
        print("error: invalid report", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

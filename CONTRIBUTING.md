# Contributing

Try a small synthetic document first. File a bug with the smallest reproducible
plan, Python version, expected result and actual result. Remove private data,
keys and model transcripts. Use [the security policy](SECURITY.md) for sensitive
reports.

## Development

Use a virtual environment with Python 3.11 or newer. From a checkout run

```sh
python -m pip install -e ".[openai,agents]" "ruff==0.17.8" "mypy==2.5.0" build
python -m unittest discover -s tests -v
ruff check src tests examples
ruff format --check src tests examples
mypy src
agent-coordinator benchmark --rounds 2
node --check src/agent_coordinator/static/app.js
node --check src/agent_coordinator/static/activity.js
python -m build
```

When changing packaging or the project description, check both distributions
with `python -m pip install "twine==7.0.0"` and
`python -m twine check --strict dist/*` after a clean build. Keep the links
in `PYPI.md` absolute so they work on the package index. CI checks the
metadata on Linux with Python 3.14.

The SDK integration tests use an in-process fake endpoint and a synthetic
credential. No model access is required. Baseline tests use the standard
library and skip the optional SDK checks if the extra is absent.

For concurrency changes, prefer explicit events over timing assumptions.
Cover stale replies, failure propagation, cancellation and call limits.
For UI changes, check both languages, keyboard navigation, report invalidation
after edits, and JSON export. Please keep contributions focused and explain
how to reproduce the change. Contributors should only submit code they have
the right to distribute under the project's MIT license.

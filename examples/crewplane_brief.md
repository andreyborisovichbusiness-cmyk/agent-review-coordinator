# Crewplane · check a change brief before review

An independent example for the [Review an Existing Change recipe](https://github.com/crewplaneai/crewplane/blob/e382f5d18747f75eb71511992b85b1d8be55c264/docs/examples/review-existing-change.md).
It checks the input to `change.scope` for ambiguous slash dates and unfinished inline Markdown links. Two local reviewers work on the same brief. No URL is fetched.

## Run the controls

Use Python 3.11 or newer. The portable ZIP contains the example, its tests and Agent Coordinator 0.2.1 under the MIT license. Run it directly or unpack it to inspect the Python files.

```sh
python -I crewplane-brief.zip
python -I crewplane-brief.zip --test
```

The first command checks an original brief, a copy with two deliberate problems and a corrected copy. Expect `0 → 1 → 0` in the JSON and an overall exit code of 0. Both findings point to line 3. The second command runs six offline tests.

From an Agent Coordinator checkout with the base package installed, replace `python -I crewplane-brief.zip` with `python examples/crewplane_brief.py`. Use `python -m unittest discover -s tests -p test_crewplane_brief.py` for source tests.

## Try a project

Choose one command. These modes only read the specified files.

```sh
python -I crewplane-brief.zip --checkout /path/to/crewplane
python -I crewplane-brief.zip --project /path/to/initialized-project
python -I crewplane-brief.zip --brief /path/to/change-brief.md
```

The first two modes recognize the stock `change.brief` input in `review-existing-change-example.task.md`. A checkout uses `src/crewplane/example_templates/example-templates/`. An initialized project uses `.crewplane/workflows/example-templates/`. Use `--brief` with the actual input file if your workflow differs.

For an advisory check, inspect the JSON before running Crewplane. To require a clean brief before validation in a POSIX shell, run this from the initialized project with the relevant profiles already configured.

```sh
python -I /path/to/crewplane-brief.zip --project . &&
  crewplane validate .crewplane/workflows/example-templates/review-existing-change-example.task.md
```

| Exit | Meaning |
| --- | --- |
| 0 | Both checks passed |
| 1 | Review the flagged lines |
| 2 | Check the path, template, dependencies or input |
| 3 | Checks or the mock workflow failed |

Use nonblank UTF-8 files up to 64,000 bytes. Only the first five matching line numbers per rule are shown. Examples in code blocks can trigger warnings. A pass cannot establish that a destination exists or a date is correct.

## Run the actual workflow with mock providers

In a Python 3.13+ environment with Crewplane 0.4.7 installed, run

```sh
python -I crewplane-brief.zip --mock
```

The example initializes a temporary project and verifies its mock configuration. It gives the default mock profile the two names referenced in the recipe, `claude` and `codex`. It checks the generated brief, runs Crewplane validation and starts the mock workflow only if those checks pass. Look for output files reported for `change.brief`, `change.scope`, `change.review` and `change.verify`. The temporary directory is removed at the end. Your project and provider settings stay untouched. Crewplane recommends Linux, macOS or WSL.

## Feedback

In the [Crewplane discussion](https://github.com/crewplaneai/crewplane/discussions/122), share the Python version, mode, exit code and whether a flagged line was useful. Keep briefs, paths and logs private.

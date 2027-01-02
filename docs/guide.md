# Integration guide

[Overview](../README.md) · [Local example](../examples/agents.py) · [Plan example](../examples/review.json)

## Choosing an interface

| Interface | Use it for | State |
| --- | --- | --- |
| `studio` | Trying built-in checks, exporting a plan and replaying saved reviews | Current browser tab |
| `benchmark` | Comparing local calls and verifying report equality | One experiment |
| `review` | CI jobs, JSON reports and trusted plan files | One batch |
| `review_document` | A batch of dates, links and clarity checks | One batch |
| `run_workflow` | A graph of named agents with explicit dependencies | One immutable batch |
| `Coordinator` | Long-lived integrations where a source can change mid-call | One event loop |

## Plan format

A plan is a JSON object with one field, `steps`, containing 1–32 entries.
The declaration order controls output order. Execution follows the dependencies.

```json
{
  "steps": [
    {"name": "references", "reviewer": "links", "question": "Find missing links."},
    {"name": "decision", "reviewer": "editor", "needs": ["references"], "question": "Summarize unresolved findings."}
  ]
}
```

| Field | Contract |
| --- | --- |
| `name` | Unique ID. Start with a lowercase ASCII letter, then use lowercase letters, digits, underscores or hyphens. Maximum 48 characters. |
| `reviewer` | Registered agent ID in the same format. Several steps may use one reviewer. |
| `question` | Trusted instructions of 1–2,000 characters, interpreted by the selected reviewer. |
| `needs` | Optional list of distinct step IDs. Order is preserved in the input reports. |

The runner validates the graph before executing any callback. A step receives
the original document and only the reports named by `needs`. A callback failure
blocks downstream steps. An accepted report with verdict `attention` is valid
input. Independent branches continue. Distinct step names identify distinct jobs
even if their questions match.

## Built-in checks

The offline reviewers follow fixed rules. Their question text documents the
task for other providers. Editing a question does not change a local rule.

| Reviewer | Looks for | Limit |
| --- | --- | --- |
| `dates` | Slash dates with month and day both in 1–12 | Flags potential ambiguity, does not validate the calendar |
| `links` | Empty, fragment-only `#`, TODO, TBD or scheme-only Markdown targets | Simple inline syntax, never fetches URLs |
| `clarity` | Draft markers or more than 30 words in a sentence on a line | A heuristic, code blocks and abbreviations can affect it |
| `editor` | Summary of explicitly supplied reports | Needs at least one dependency |

Evidence includes up to five matching lines per reviewer. Each excerpt shows
at most 140 source characters, plus ellipses for omitted text. The dates and
links checks shift the excerpt just enough to show the first ambiguous date
or the end of the first placeholder. The clarity check keeps the first
editorial marker in view. For long sentences without a marker, it shows
the start of the trimmed line. Use the line number to inspect the original text.

### Try the local links check

Run this command from the repository root using the synthetic example.

```sh
agent-coordinator review examples/local-link-check.md --checks links --json
```

In the JSON, find the row in `checks` with `reviewer: "links"`. It has
`status: "accepted"` (the check completed) and `report.verdict: "attention"`.
The `report.finding` is `Missing link destination`, and `report.evidence`
shows the empty destination on L3 and a bare `#` placeholder on L4.
L5 has a relative destination (`not-created.md`) and is
not flagged, even though that file does not exist beside the fixture.

The check only matches simple inline Markdown placeholder syntax. No
destination is fetched, and no file existence, fragment validity or page
availability is checked. A passing report is not proof that links work.
The command exits with code 0 when the check completes. Adding
`--fail-on-attention` makes this example exit with code 1.

### Check staged Markdown before a commit

The hook is available from the Git checkout with Python 3.11+.
To try it once, install [pre-commit](https://pre-commit.com/) in a development
environment. From the root of the repository you want to check, run this
POSIX shell command after staging changes.

```sh
pre-commit try-repo https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator agent-coordinator-links
```

For repeatable use, review the revision printed by `try-repo`. Add this entry
under `repos` in your `.pre-commit-config.yaml`, replacing the placeholder
with that full commit ID. Run `pre-commit run agent-coordinator-links` to
test it. Run `pre-commit install` only if you want to enable hooks on commit.

```yaml
- repo: https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator
  rev: REPLACE_WITH_REVIEWED_COMMIT_ID
  hooks:
    - id: agent-coordinator-links
      # Optional scope for this repository
      files: '(?i)^(README\.md|docs/.*\.(md|markdown))$'
```

The first setup downloads the hook and builds an isolated environment.
The check itself runs locally. No model, key or URL fetch is involved.
The hook reads regular `.md` and `.markdown` files from the Git index.
An unstaged fix will only count after `git add`. A renamed document is
checked at its new path. Deleted paths and symlinks are ignored.

If you installed this checkout with `python -m pip install .`, run
`agent-coordinator-staged` from the repository root to check staged changes.
Use `agent-coordinator-staged -- README.md "my guide.md"` to select index
paths explicitly, including unchanged files. Pre-commit uses this mode
for its filters and `--all-files`. Identical blobs share one review within
an invocation. Reports show each affected path and its first flagged line
without displaying the document text.

- Exit 0 means no findings or no matching paths.
- Exit 1 means a link destination is empty or looks unfinished.
- Exit 2 means the index or a document could not be checked. Each document
  must be nonblank UTF-8 and at most 64,000 bytes, including any BOM.

The [local links check](#try-the-local-links-check) is a text heuristic.
Literal examples in code blocks and intentional `#` targets can trigger it.
Exclude such files in the hook configuration. It does not check whether a
relative file, anchor or remote page exists.

### Review the staged README

To review the exact staged version, rather than edits in your working
copy, run this from the repository root in a POSIX shell:

```sh
(
  staged=$(mktemp) || exit 2
  trap 'rm -f "$staged"' 0
  git show :README.md > "$staged" || exit $?
  agent-coordinator review - --checks links --fail-on-attention < "$staged"
)
```

`git show :README.md` reads the index, so the recipe still reviews the
old text if you have edited the working file after `git add README.md`.
The temporary file preserves the staged bytes and keeps a failed Git
command from being hidden by the review command's exit status. If the
path is not staged, Git reports the error and the review does not run.

Try a synthetic README in a temporary Git repository. Create it with a
bare fragment placeholder, stage it, then correct the working file:

```sh
printf '[Guide](%s)\n' '#' > README.md
git add README.md
printf '[Guide](guide.md)\n' > README.md
```

The recipe reports `Missing link destination` on L1 and exits 1. Stage
the corrected file and run it again: the review finds no matching
placeholder and exits 0. This only checks the local link syntax; it does
not verify that `guide.md` exists. No API key or Git hook is needed.

### Compare overlapping and sequential requests

Run `python examples/request_overlap.py` from the repository root after
installing the package. Two callers join one unfinished review. The JSON
shows two requests, one call and one shared request under `overlapping`.
After the result arrives, a third identical request starts a new call.
The `sequential` counts are cumulative across both phases. They show three
requests, two calls and one shared request.

### Replay the editor decision

In Studio, open **Replay Lab** and select **Three checks**. First spell
out the date. The editor still needs the missing link report. Restore the
link check to let the editor run. An ambiguous date yields a valid report
that the editor can use. The simulated timeout yields no report.

Run `python examples/replay_lab.py` to reproduce all four combinations
with local Python callbacks. The interface illustrates the order of events.
It does not measure reviewer latency.

## Python API

A reviewer is an async function accepting `(assignment, question)` and returning
a `Report(finding, evidence, next_step, limitation, verdict)`. The four text
fields each require 1–4,000 characters. Verdicts are `pass`, `attention` or
`info`. `Assignment.inputs` is a tuple of pairs of step name and report.

Use `Coordinator.assign(item, revision, reviewer, excerpt)` with one reviewer
or a sequence of distinct reviewers. Use a monotonically increasing positive
revision for each item. For a team, choose one assigned reviewer when calling
`submit(item, question, reviewer=name)`. Reordering the same team is a no-op.
A change of team invalidates every prior assignment for that item, including
an A → B → A handoff. A change of text or input reports requires a new revision.

```python
from agent_coordinator import Superseded


async def checked_review(desk, item, question):
    assignment = desk.assignment(item)
    try:
        report = await desk.submit(item, question)
    except Superseded:
        return None
    if desk.current(assignment):
        return report
    return None
```

The coordinator checks freshness before execution and at completion. Preserve
the assignment object and recheck it before any later use. An external store
should enforce its own revision condition atomically when writing a result.

Overlapping requests with the same assignment and exact question share a
task. Cancelling one caller leaves the task running. Results are not cached
after completion. Use `forget(item)` when retiring an item. This also removes
its revision history. Exit the async context to cancel outstanding work.
An individual provider may still charge for a call that already started.

| Coordinator option | Default | Scope |
| --- | ---: | --- |
| `limit` | 2 | Concurrent active callbacks |
| `max_pending` | 64 | Unique running and waiting jobs. Extra jobs raise `CapacityExceeded`. Joining existing work is allowed. |
| `max_calls` | None | Lifetime cap on callback starts, including retries. Raises `BudgetExceeded` when spent. |
| `timeout` | 30 s | Cooperative asyncio timeout per attempt, after queueing |
| `retries` | 0 | Up to five retries, only for `TransientError` |
| `backoff` | 0.25 s | Initial delay, doubled on each retry outside the concurrency slot |

Batch functions use `attempt_timeout`. The CLI uses 45 seconds per attempt,
a maximum of three starts by default and no retries. It rejects an oversized
plan before starting. Async callbacks must yield control and allow cancellation.
Use your own external cost controls for provider requests.

## Output and CI

Inputs are UTF-8 files of up to 64,000 bytes. Use `-` to read a document from
standard input. The plan must be a separate trusted file. `--json` writes a
versioned object with `schema_version`, `revision`, `checks`, `stats` and `trace`.
CLI and Studio results include `provider`. A report contains document excerpts.

Each row contains `reviewer` and `status`. Workflow rows also carry `name` and
`needs`. Only `accepted` rows contain `report`. Other statuses include `blocked`
(with `blocked_by`), `timeout`, `invalid_report`, `transient_error`,
`reviewer_error`, `refused`, `budget_exhausted`, `superseded` and `cancelled`. Check the
status before using a result. Stats count callback invocations separately from
caller requests. Blocked steps never consume a call.

| Exit code | Meaning |
| ---: | --- |
| 0 | All selected steps completed |
| 1 | At least one finding needs attention and `--fail-on-attention` was chosen |
| 2 | Invalid input, arguments or configuration |
| 3 | One or more steps failed or were blocked, or a provider error occurred |
| 130 | Interrupted by the operator |

Our [GitHub Actions workflow](../.github/workflows/ci.yml) runs a simple document
check against the proposed README on pushes and pull requests. The command
`agent-coordinator review README.md --checks links --fail-on-attention` exits
with code 1 if it finds an empty or placeholder Markdown destination. It
does not visit links or require an API key.

## Reading the timeline

Each entry in `trace` has a `step` identifier, an `event` and an integer
`at_us` offset from the batch's monotonic clock origin, in microseconds.
In independent reviews the step ID is the reviewer name. Workflow events use
the unique step name. The array preserves order even for identical timestamps.

- `start` marks entry into the reviewer after acquiring a concurrency slot.
- `finish` marks the end of the invocation, including errors and cancellation.
  Look up the corresponding row in `checks` for the outcome.
- `blocked` means a required input failed. There was no invocation.
  When replay reaches this event, Studio shows the direct step IDs in
  `blocked_by` alongside the full list of inputs. Rewinding hides the cause.
  A missing list, duplicate ID or ID outside `needs` leaves the generic status.

Studio uses these recorded offsets for its bars, with a minimum visible width
for short calls. Replay advances one event at a time at a fixed pace.
**Previous event** and **Next event** pause playback and move one event at
a time. The arrow buttons on narrow screens do the same thing. Local
rules may run too quickly to overlap. Async reviewers can overlap when they
yield to the event loop. There is no live connection back to the original run.
Use **Open report** with review JSON from 0.2 or 0.3 (up to 8 MB), including CLI
output from either provider. The file stays in the browser. A saved workflow
contains only the plan and cannot be replayed as a run.

## Replay Lab

[Open the browser demo](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/) or choose **Replay Lab** in Studio.
The local page ships with the Python package. It runs offline in its own tab.
The initial view shows the end of a synthetic run. Select **Replay** to start.

1. With two simultaneous requests, A reads 09:00. At two seconds the editor
   changes the draft to 10:00. B answers first. A finishes at 6.5 seconds.
   The last-reply baseline shows 09:00. The coordinator keeps 10:00.
2. Raise B’s delay to six seconds. Both approaches finish at 10:00. Scrub
   between the replies to see the coordinator wait for the current version.
3. Disable auto-edit, replay and choose **Edit hours now** before A finishes.
   Replay retains the manual edit time. Changing a setting prepares a new
   run. Use the arrow keys on the timeline to step by a quarter second.
4. Choose one reader to see zero shared calls. Eight simultaneous readers
   share one original call. A revision always requires its own new call.

The event log and JSON snapshot cover the selected point in the simulation.
This JSON describes an illustrative schedule, separate from a Studio review
report. No model or network service is called. For measured callback counts
use the Python benchmark.

## Empty-directory walkthrough

You can run a complete check and replay from any empty directory using only
the base package and Python 3.11 or newer. No repository files, optional
extras or API keys are required.

The commands below work in Bash and PowerShell 7.3 or later. In other
shells, you can also create the same three-line note in a UTF-8 editor.

1. Install the base package in a virtual environment.

   ```sh
   python -m pip install agent-review-coordinator
   ```

2. Create a short UTF-8 Markdown file (`note.md`) containing one ambiguous
   slash date.

   ```sh
   python -c 'from pathlib import Path; Path("note.md").write_text("# Release Note\n\nThe workshop is scheduled for 03/04/2027.\n", encoding="utf-8")'
   ```

3. Run the local `dates` check and save the JSON report.

   ```sh
   agent-coordinator review note.md --checks dates --json > report-v1.json
   ```

   `report-v1.json` records `status: "accepted"` and `verdict: "attention"`
   with `"finding": "Ambiguous date"` and
   `"evidence": "L3 · The workshop is scheduled for 03/04/2027."`. Saved
   reports can contain text excerpts from the reviewed document, so keep them
   private if the source is sensitive.

4. Start Studio (`agent-coordinator studio --open`), choose **Open report**
   and select `report-v1.json`. On the timeline, expect a single `dates` bar
   spanning its recorded `start` and `finish` events in `trace`. The timeline
   records microsecond offsets from the start of the batch. Studio draws
   even very short runs with a minimum visible width.

5. Replace the ambiguous date with an unambiguous ISO date and rerun the
   review to a separate report file.

   ```sh
   python -c 'from pathlib import Path; Path("note.md").write_text("# Release Note\n\nThe workshop is scheduled for 2027-03-04.\n", encoding="utf-8")'
   agent-coordinator review note.md --checks dates --json > report-v2.json
   ```

   In `report-v2.json`, the `dates` check still reports `status: "accepted"`,
   but its verdict changes from `"attention"` to `"pass"`, with
   `"finding": "No matches"` and `"evidence": "Lines checked — 3"`. Open
   `report-v2.json` in Studio with **Open report** to compare the updated
   verdict.

## Cancel one caller

Cancelling one caller's future only stops that waiter. If another caller is
waiting on the same shared review, the callback keeps running and the other
caller still receives the report. Closing the coordinator (leaving its async
context) is different — it cancels outstanding work for everyone. See
`examples/cancel_waiter.py` for a runnable demonstration.

## Shareable counts

Use this offline example with a saved schema version 1 report from a batch
or a workflow. Run it from a source checkout.

```bash
python examples/review_counts.py path/to/report.json
```

The script prints six numbers. The accepted, blocked and other failed steps
add up to the total. Attention findings are a subset of accepted steps.
The callback count shows how many reviewers started. Blocked steps never
start a callback. The summary leaves out names, excerpts, paths and times.
It cannot be replayed in Studio. Keep the original file private.

## Blocked workflow example

`examples/blocked_review.py` runs three steps offline: `dates` passes, `links`
raises a reviewer error and `summary` needs both, so it is blocked by `links`
alone. The editor callback never runs.

```sh
python examples/blocked_review.py > blocked.json
python -m agent_coordinator studio --open
```

In Studio choose **Open report** and select `blocked.json`. Replay to the end:
`summary` shows `links` as its blocker, while `dates` stays in the input list
as accepted. Rewind to see the cause disappear.

## Benchmark method

Run `agent-coordinator benchmark --rounds 10 --json` or call
`await benchmark(rounds=10)` from `agent_coordinator.benchmark`. The command
accepts 1–100 rounds. Studio uses exactly ten. Both paths use the same local
rules for dates, links and clarity, the same sample texts, and two execution
slots. Each round submits 12 requests per path for each scenario.

| Scenario | Documents submitted to each reviewer in a round |
| --- | --- |
| `distinct` | A, B, C, D in one burst |
| `pairs` | A, B, A, B in one burst |
| `burst` | A, A, A, A in one burst |
| `sequential` | A in each of four waves, waiting for all three answers between waves |

The direct path invokes a callback per request. The coordinated path submits
the entire burst before yielding to the event loop. It can share calls for
the same assignment and exact question until completion. Every path counts
callback entries. The benchmark checks each result in request order and
verifies the counts against coordinator stats before reporting
`100 × (baseline_calls − coordinated_calls) / baseline_calls`.

No scenario contacts an API. Distinct named steps in a plan remain distinct
even if they have identical text. A typical one-off plan may save zero calls.
The benchmark does not measure model quality, cash savings or network speed.

## OpenAI

From a checkout, install the optional dependency in a virtual environment.

```sh
python -m pip install ".[openai]"
```

Set `OPENAI_API_KEY` through your environment or secret manager. Select a model
available to your account that supports [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
Review the document, plan and provider cost before authorizing a request.
Replace `MODEL_ID` with your model identifier.

```sh
agent-coordinator review examples/guide.md --provider openai --model MODEL_ID --allow-remote --checks dates --max-calls 1 --json
```

The [adapter](../src/agent_coordinator/provider.py) calls the official async
Python SDK using the Responses API. Every executed step sends the document,
its instructions and any declared input reports. Custom reviewer names identify
roles on the selected model. The adapter exposes no tools to the model. The
CLI sets `store=False`, disables SDK retries and limits each response to
1,500 output tokens. Review [provider data controls](https://developers.openai.com/api/docs/guides/your-data)
and [pricing](https://openai.com/api/pricing/) before use. A refusal or
incomplete response fails the step. The workspace in your browser never
invokes this adapter.

## OpenAI Agents SDK

The [Agents SDK adapter](../src/agent_coordinator/agents_sdk.py) is optional.
Install it from a checkout. Apply the same model, data and billing precautions
as above. The second command sends the example document to OpenAI.

```sh
python -m pip install ".[agents]"
agent-coordinator review examples/guide.md --provider agents --plan examples/review.json --model MODEL_ID --allow-remote --max-calls 3 --json > review-v1.json
```

Each step builds a tool-free [Agent](https://openai.github.io/openai-agents-python/agents/)
with a structured report type. The coordinator controls dependencies and
concurrency. [Runner.run](https://openai.github.io/openai-agents-python/running_agents/)
gets the original document and only the declared reports. It runs with
`max_turns=1`, no session, SDK tracing disabled and the Responses model
configured with `store=False` and a 1,500 output token limit. The CLI disables
client retries. A refusal blocks dependent steps. The local timing array is
independent of SDK tracing. Keep the report private if it contains excerpts.

To share in-flight SDK work in a Python host, pass an authenticated
`AsyncOpenAI` client configured with `max_retries=0`. The host is responsible
for consent, client lifetime and provider charges.

```python
import asyncio

from agent_coordinator import Coordinator
from agent_coordinator.agents_sdk import agents_reviewers


async def review_once(client, model, text):
    reviewers = agents_reviewers(client, model, "en", ["dates"])
    async with Coordinator(reviewers, max_calls=1, timeout=45) as desk:
        desk.assign("guide", 1, "dates", text)
        question = "Which dates are ambiguous?"
        results = await asyncio.gather(
            desk.submit("guide", question), desk.submit("guide", question)
        )
        return results, desk.stats
```

The offline [integration tests](../tests/test_provider.py) exercise the
installed SDK with a simulated HTTP transport. They cover shared requests,
structured reports, input boundaries, refusals, incomplete messages and
provider errors. They do not test a live model.

## What to build on top

For applications with long-running workers, use your own durable queue, a
transactional source of revisions and a per-tenant authorization layer.
The library does not provide process isolation, durable recovery, human
approval of actions or independent verification of evidence.

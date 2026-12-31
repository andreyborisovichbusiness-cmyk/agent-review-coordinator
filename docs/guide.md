# Integration guide

[Overview](../README.md) · [Local example](../examples/agents.py) · [Plan example](../examples/review.json)

## Choosing an interface

| Interface | Use it for | State |
| --- | --- | --- |
| `studio` | Trying built-in checks, exporting a plan | Current browser tab |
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

The evidence includes up to five matched lines per reviewer and up to 140
characters per line. A matching token can be beyond that excerpt. Check the
referenced line before relying on the result.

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
versioned object with `schema_version`, `revision`, `checks` and `stats`.
CLI and Studio results include `provider`. A report contains document excerpts.

Each row contains `reviewer` and `status`. Workflow rows also carry `name` and
`needs`. Only `accepted` rows contain `report`. Other statuses include `blocked`
(with `blocked_by`), `timeout`, `invalid_report`, `transient_error`,
`reviewer_error`, `budget_exhausted`, `superseded` and `cancelled`. Check the
status before using a result. Stats count callback invocations separately from
caller requests. Blocked steps never consume a call.

| Exit code | Meaning |
| ---: | --- |
| 0 | All selected steps completed |
| 1 | At least one finding needs attention and `--fail-on-attention` was chosen |
| 2 | Invalid input, arguments or configuration |
| 3 | One or more steps failed or were blocked, or a provider error occurred |
| 130 | Interrupted by the operator |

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

## What to build on top

For applications with long-running workers, use your own durable queue, a
transactional source of revisions and a per-tenant authorization layer.
The library does not provide process isolation, durable recovery, human
approval of actions or independent verification of evidence.

# Agent Coordinator

[![PyPI](https://img.shields.io/pypi/v/agent-review-coordinator?label=PyPI&color=187257)](https://pypi.org/project/agent-review-coordinator/)
[![Python](https://img.shields.io/pypi/pyversions/agent-review-coordinator)](https://pypi.org/project/agent-review-coordinator/)
[![CI](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/workflows/ci.yml)
[![GitHub downloads](https://img.shields.io/github/downloads/andreyborisovichbusiness-cmyk/agent-review-coordinator/total?label=GitHub%20downloads&color=187257)](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases)
[![MIT](https://img.shields.io/github/license/andreyborisovichbusiness-cmyk/agent-review-coordinator)](LICENSE)

Run independent reviews in parallel, share duplicate requests while a review
is running and keep late replies from replacing the current answer. Use
local rules, your own Python callbacks or the optional OpenAI adapters.

[Try Replay Lab in your browser](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/) · [Project site](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/) · [Watch the 40-second demo](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/#demo) · [Guide](docs/guide.md) · [OpenAI Agents SDK](docs/guide.md#openai-agents-sdk) · [Русский](README.ru.md)

[Why did the editor stop?](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/?scene=workflow) · [0.3.2 results and reproducible measurements](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/results/)

## Try it in a minute

Use Python 3.11 or newer in a virtual environment. Install from [PyPI](https://pypi.org/project/agent-review-coordinator/)
and try the built-in museum guide.

```sh
python -m pip install agent-review-coordinator
agent-coordinator demo
agent-coordinator studio --open
```

The demo sends three requests to two simulated reviewers. The opening time
changes during the first review. Look for `"current": "10:00"` in the output.
Studio opens a local editing workspace with a sample document. Select
**Replay** to see how three checks feed the editor. Stop Studio with Ctrl+C.

The base package uses the standard library and runs without an API key.
Studio binds to the loopback interface and uses local rules only.

[![Watch Studio review a museum guide and compare callback counts](docs/media/poster.jpg)](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/#demo)

[Download the MP4](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/media/demo.mp4) · [Transcript](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/#transcript) · [Compare call counts](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/#benchmark)

For commands that use `examples/`, clone the [repository](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator) or
extract the [source archive](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/tag/v0.3.2)
and work from its top-level directory. To install from source, run
`python -m pip install .` there. On Windows, `start-studio.cmd` starts the
Russian interface from the checkout.

[Contributing](CONTRIBUTING.md) · [Good first issues](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) · [Share integration feedback](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues/new?template=integration.md)

## Replay a review

Studio opens with a local review. Use **Replay** to step through the recorded
calls, or drag the slider to see which reviewers were active when the editor
received their findings. Each bar spans the measured start and finish of a
callback. Playback slows down the events so short calls are visible.
Use **Previous event** or **Next event** to pause and move one step.
The [cancellation example](docs/guide.md#cancel-one-caller) shows what
happens if one of two callers leaves. To share only the numbers, use
[review counts](docs/guide.md#shareable-counts) from the source checkout.

```sh
agent-coordinator review examples/guide.md --plan examples/review.json --json > review-v1.json
```

Use **Open report** to inspect this file in Studio. The viewer can also read
reports from the [OpenAI Agents SDK adapter](docs/guide.md#openai-agents-sdk).
Opening a file runs no agents and sends no data to a provider. If a failed
check blocked the editor, advance to the blocked event to see which direct
input failed. Rewind to an earlier event to inspect the preceding checks.
Try the [offline blocked workflow](docs/guide.md#blocked-workflow-example)
to see a failed link check stop the editor while the date check succeeds.
To run an end-to-end review and replay from an empty directory without
cloning the repository, follow the
[empty-directory walkthrough](docs/guide.md#empty-directory-walkthrough).

## Measure call savings

[See the 100-round measurements, raw JSON and three contributor reports](docs/measurements/0.3.0/README.md).
[Try the Markdown check in GitHub Actions](docs/measurements/0.3.0/README.md#try-it-in-another-repository).

Choose **Call savings** in Studio or run the same offline comparison.

```sh
agent-coordinator benchmark
agent-coordinator benchmark --rounds 10 --json
```

| Synthetic workload, 10 rounds | Direct calls | Coordinated calls | Saved |
| --- | ---: | ---: | ---: |
| Distinct questions or assignments | 120 | 120 | 0% |
| Two simultaneous copies of each request | 120 | 60 | 50% |
| Four simultaneous copies of each request | 120 | 30 | 75% |
| Four waves, each after the previous results | 120 | 120 | 0% |

The [benchmark](src/agent_coordinator/benchmark.py) counts actual local callback
starts and compares every delivered report with its direct equivalent. The
amount saved depends on overlap. These measurements do not predict token usage,
API bills or elapsed time. [Method and limits](docs/guide.md#benchmark-method).

## Why revisions matter

Two callers ask when a museum opens. While the first reviewer is working,
an editor changes the guide from 09:00 to 10:00. The old answer arrives last.
The [offline demo](src/agent_coordinator/demo.py) reproduces the race with
events and simulated reviewers.

| Requests | Calls | Shared | Superseded calls | Current answer |
| ---: | ---: | ---: | ---: | --- |
| 3 | 2 | 1 | 1 | 10:00 |

Both original waiters get `Superseded`. The example measures one controlled
scenario. Savings in another workflow depend on overlapping requests.

## Run a team

```sh
agent-coordinator review examples/guide.md --plan examples/review.json --json
python examples/agents.py
```

```mermaid
flowchart LR
  A[Guide] --> B[Dates]
  A --> C[Links]
  B --> D[Editor]
  C --> D
  D --> E[Human review]
```

The first command runs a [three-step plan](examples/review.json). The date
and link checks can start independently. A failed dependency blocks its
editor while unrelated work continues. A successful check can flag an issue
for the editor. The second example registers two custom Python callbacks.

Without `--json`, the CLI lists direct blockers. For example, if only the
link check fails, it prints `[decision] blocked (blocked by references)`.

In Studio, **Save workflow** exports just the steps. **Save JSON** includes
findings and may contain document excerpts. To reuse a saved four-step plan,
run `agent-coordinator review examples/guide.md --plan workflow.json --max-calls 4`.

## Use it in an application

```python
import asyncio
from agent_coordinator import Coordinator, Report


async def reviewer(doc, question):
    return Report("Ready for review", doc.excerpt, "Check the sign", "Draft only")


async def main():
    async with Coordinator({"editor": reviewer}, limit=2, max_calls=5) as desk:
        desk.assign("guide", 1, "editor", "Doors open at 10:00.")
        current = desk.assignment("guide")
        left = desk.submit("guide", "Check the schedule")
        right = desk.submit("guide", "Check the schedule")
        reports = await asyncio.gather(left, right)
        if desk.current(current):
            print(reports[0].finding, desk.stats.calls)


asyncio.run(main())
```

Register a trusted async callback for each specialist. To use OpenAI, install
the optional extra and follow the [provider instructions](docs/guide.md#openai).
Remote runs require an explicit model and permission flag and can incur API fees.

## Integration examples

[Check staged Markdown before a commit](docs/guide.md#check-staged-markdown-before-a-commit)
with an optional Git hook available from this checkout. It reports placeholder
links in the index, including partially staged files.

Try one of three [framework examples](examples/frameworks.md) with synthetic drafts and no API key.

- [LangGraph](examples/frameworks.md#langgraph) shares one pending review between preview and export.
- [CrewAI](examples/frameworks.md#crewai) holds a draft until both local checks pass.
- [AutoGen Core](examples/frameworks.md#autogen) rejects a late reply after an edit.

### Project examples

- [Crewplane](examples/crewplane_brief.md) checks a Markdown brief before `change.scope`. Try it on a copy or run the four-stage recipe with mock providers.
- [VanGong](examples/vangong_review.md) replays an edit while two callers await a review. Try two artifact snapshots or exercise the API models in an in-memory table.

Both examples start offline with synthetic data. They are maintained here independently.
Download [crewplane-brief.zip](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/crewplane-brief.zip)
or [vangong-review.zip](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/vangong-review.zip)
and check the [SHA-256 sums](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases/download/v0.2.1/integration-SHA256SUMS.txt).
With Python 3.11 or newer, run the downloaded file directly.

```sh
python -I crewplane-brief.zip
python -I vangong-review.zip
```

Append `--test` to run the six offline tests bundled with either example.

## Operating limits

Use one coordinator per event loop and trust boundary. State is in memory.
Callbacks run in the Python process. The application owns credentials, spending
limits, permissions, persistent storage and any decision to act on a result.
The [security guide](SECURITY.md) explains the boundaries.

```sh
python -m unittest discover -s tests -v
```

The optional SDK tests use an in-process transport and skip when the extra
is absent. See [release notes](CHANGELOG.md) for the changes in version 0.3.2.

# Agent Coordinator

**One review per in-flight request. One answer for the current revision.**

Agent Coordinator is a Python library and command-line tool for coordinating
asynchronous reviewers. Run independent agents in parallel, give an editor
only the reports it needs and stop a late reply from replacing a newer answer.

[Русская инструкция](README.ru.md) · [Python API and workflow format](docs/guide.md) · [Contributing](CONTRIBUTING.md) · [MIT](LICENSE)

## Try it in a minute

From a checkout, use Python 3.11 or newer in a virtual environment.

```sh
python -m pip install .
agent-coordinator demo
agent-coordinator studio --open
```

The base package has **no runtime dependencies**. The browser workspace runs
on the loopback interface and uses local rules only. No account or API key is
needed. Stop the server with Ctrl+C. On Windows, `start-studio.cmd` starts the
Russian interface directly from source. Switch languages in the top bar.

![Local workspace reviewing dates and links in a museum guide](docs/studio-en.jpg)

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

## Operating limits

Use one coordinator per event loop and trust boundary. State is in memory.
Callbacks run in the Python process. The application owns credentials, spending
limits, permissions, persistent storage and any decision to act on a result.
The [security guide](SECURITY.md) explains the boundaries.

```sh
python -m unittest discover -s tests -v
```

The optional SDK tests use an in-process transport and skip when the extra
is absent. See [release notes](CHANGELOG.md) for the scope of version 0.1.0.

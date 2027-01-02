# Agent Coordinator

Run independent document reviews concurrently, share identical requests while
they are in flight, and keep late replies from replacing the current revision.
A workflow can pass selected reports to an editor or explain which input
blocked it.

Requires Python 3.11 or newer. The base package uses the standard library.
The following examples run offline without an API key.

[Try Replay Lab in a browser](https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/lab/) or open **Replay Lab** in Studio
for the same simulation offline. Set the number of readers, change the opening
time during a review, and see which answer survives a late reply.
Switch to **Three checks** to see how a missing report blocks the editor.
Restore the link check and inspect the resulting decision one step at a time.

[Framework examples](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/v0.3.2/examples/frameworks.md) · [Measured call counts and limits](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/tree/v0.3.2/docs/measurements/0.3.0)

## Quick start

For a version published on PyPI, install with
`python -m pip install agent-review-coordinator`. You can also install the
wheel from [GitHub Releases](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/releases).

```sh
agent-coordinator demo
agent-coordinator benchmark --rounds 2
agent-coordinator studio --open
```

The demo simulates two readers waiting for the same answer when a document
changes. Three requests start two reviews. The latest opening time is
`10:00` even though the earlier answer arrives last. The benchmark counts
local callback starts on synthetic workloads. Savings depend on overlap.

Studio runs on the loopback interface. Review a short document, replay events
and inspect dependencies in English or Russian. Stop the server with Ctrl+C.

## Review a document in Python

```python
import asyncio

from agent_coordinator import review_document

result = asyncio.run(
    review_document("Open 04/05/2027. See [hours](#).", checks=["dates", "links"])
)
for check in result["checks"]:
    report = check["report"]
    print(check["reviewer"], report["verdict"], report["evidence"])
```

Both checks flag the example. For a file, run
`agent-coordinator review guide.md --checks dates,links --json`.
Use `-` for standard input. Input must be UTF-8 and at most 64,000 bytes.

## Integrations and limits

The `openai` extra adds the OpenAI Responses adapter. The `agents` extra
adds the OpenAI Agents SDK adapter. Remote CLI reviews require an explicit
provider, model, API key and `--allow-remote`. These calls send document
content to the provider and may incur charges.

Use a separate coordinator per event loop and trust boundary. State lives
in memory. Run only trusted handlers and plans. Saved reports can contain
document excerpts.

[Guide and examples](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/v0.3.2/docs/guide.md) ·
[Русская инструкция](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/v0.3.2/README.ru.md) ·
[Source](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/tree/v0.3.2) ·
[MIT license](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/v0.3.2/LICENSE)

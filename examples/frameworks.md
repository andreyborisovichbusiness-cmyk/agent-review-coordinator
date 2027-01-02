# Try Agent Coordinator in a Python workflow

All three examples use the **published 0.3.2 package**, a real framework runtime
and small, invented drafts. No API key, account or model is required. Each
script checks its own result and exits with an error on a mismatch. The checks
look for empty Markdown destinations and ambiguous numeric dates. They never
fetch URLs, verify citations or assess the quality of the prose.

Pick one section. Download its linked Python file or run it from this directory.
Use a fresh Python 3.12 virtual environment for each framework. For example,
run `python -m venv .venv` and activate it with `source .venv/bin/activate`
on macOS/Linux or `.\.venv\Scripts\Activate.ps1` in PowerShell. Install in
a clean directory without project secrets or a `.env` file. Only installation
needs network access. The frameworks are optional and installed separately.
When importing code into your own application, configure tracing and telemetry
there. The example environment settings apply only to direct script runs.

## LangGraph

[Download or inspect langgraph_review.py](langgraph_review.py) · [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

```sh
python -m pip install agent-review-coordinator==0.3.2 langgraph==1.3.6
python langgraph_review.py
```

Two parallel nodes request the same link check on one draft. Preview and export
write different state keys. Both flag the placeholder destination `#`.

```json
{"preview": "attention", "export": "attention", "requests": 2, "calls": 1, "shared": 1}
```

In your graph, create one coordinator per run on the same asyncio loop and
assign the merged draft **before** fan-out. Submit from both nodes with the
same item, reviewer and question. Remove the example's event barrier and its
request counter condition together. They force overlap for this test. A later
request after completion triggers another call. Different questions or
sections should get independent checks. The counters measure local callbacks,
so this example gives no estimate of token savings or API costs.

## CrewAI

[Download or inspect crewai_review.py](crewai_review.py) · [Flows](https://docs.crewai.com/en/concepts/flows)

```sh
python -m pip install agent-review-coordinator==0.3.2 crewai==1.15.56
python crewai_review.py
```

A Flow starts with a draft, runs two local reviewers and makes a decision in
a listener. `04/05/2027` and a placeholder link hold the first draft. An ISO date
and a nonempty destination pass the second run.

```json
[{"decision": "hold", "calls": 2}, {"decision": "ready", "calls": 2}]
```

To adapt this to a writing crew, feed a synthetic copy of the writer's Markdown
to `inspect_draft`. Put your export step behind the listener. Only proceed on
`ready`. A missing or failed check cannot approve the draft. The example
makes a decision only and never exports or publishes anything. Try replacing
just one of the two problematic values. The result should still be `hold`.

## AutoGen

[Download or inspect autogen_review.py](autogen_review.py) · [AutoGen Core messages](https://microsoft.github.io/autogen/stable/user-guide/core-user-guide/framework/message-and-communication.html)

```sh
python -m pip install agent-review-coordinator==0.3.2 autogen-core==0.7.5
python autogen_review.py
```

A routed agent receives two typed messages for the same draft. The first
check is held while revision 2 finishes. When revision 1 completes its reply
contains only a superseded status. Only revision 2 has an accepted verdict.

```json
{"previous": "superseded", "current": "pass", "accepted": 1, "superseded": 1}
```

Keep one coordinator per trusted session and give each document a distinct
item key. Supply increasing revisions and remove the two test events. Check
the reply revision again immediately before writing to storage. A result can
become stale even after acceptance. This example uses the **Core** runtime
directly. It can run alongside an AgentChat application as an isolated test.
It does not replace AgentChat's routing or manage distributed workers.

## Report a result

If you want to share a run, the framework and Python versions, the expected
and observed counters, and the step where you tried the check are enough.
Please keep prompts, drafts, credentials and private logs out of public issues.
These examples are maintained independently by the Agent Coordinator project.

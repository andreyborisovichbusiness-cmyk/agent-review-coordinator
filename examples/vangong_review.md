# VanGong · review a draft while its author edits it

This independent example uses the [ArtifactOut and PatchArtifactIn fields](https://github.com/VanGong1999/ai-commerical-writing-personalagents/blob/1468c583bcb4045afa3fdbda500c9a448ea2ac0f/services/api/app/schemas.py#L63-L95). It tests what waiting callers see when an author changes the manuscript during a review.

## Replay the race

Use Python 3.11 or newer. Run the portable ZIP directly or unpack it to inspect the Python files. It contains the example, tests and Agent Coordinator 0.2.1 under the MIT license.

```sh
python -I vangong-review.zip
python -I vangong-review.zip --test
```

Two callers request the same review of version 1. An event holds the first review open until the review of version 2 completes. The two original callers receive `Superseded`. Events control the order without relying on sleeps.

```json
{"requests":3,"calls":2,"shared":1,"superseded_waiters":2,"verdict":"pass","expectedVersion":2}
```

The reviewer only looks for a TODO marker. The counters describe this specific overlap. The second command runs six offline tests.

From an Agent Coordinator checkout with the base package installed, replace `python -I vangong-review.zip` with `python examples/vangong_review.py`. Use `python -m unittest discover -s tests -p test_vangong_review.py` for source tests.

## Replay two synthetic snapshots

Save each JSON object in its own UTF-8 file. Use the same project and artifact, a positive integer version that increases, and nonblank Markdown. Each file can be up to 1,000,000 bytes.

**before.json**

```json
{"projectId":"sample","id":"chapter","version":7,"bodyMarkdown":"TODO"}
```

**after.json**

```json
{"projectId":"sample","id":"chapter","version":8,"bodyMarkdown":"The ferry arrived."}
```

```sh
python -I vangong-review.zip --snapshots before.json after.json
```

Expect `expectedVersion` to be 8. Input files are read locally. The summary omits manuscript text and IDs. Exit 0 means the race completed as expected, even when the new text contains a TODO. Exit 2 indicates bad input or missing imports. Exit 3 indicates the concurrency checks failed.

## Test with your own API models

In your existing VanGong API virtual environment (Python 3.12+), use a **trusted** checkout. This optional mode imports Python code from the directory you supply.

```sh
python -I vangong-review.zip --api-models /path/to/services/api
```

The example creates a single `Artifact` table in SQLite memory. It uses `ArtifactOut` for both snapshots and validates `expectedVersion` through `PatchArtifactIn`. After a third edit the version-2 update matches zero rows. Expect `stale_rows_updated: 0` and `stored_version: 3`. The test exercises the version predicate locally. It does not start FastAPI, issue a PATCH request or use the application's database.

## Adapt the review callback

1. Keep a coordinator for one event loop and trust boundary. Register your async reviewer as `reader`. Convert committed rows with `Snapshot.from_wire(ArtifactOut.model_validate(row).model_dump(by_alias=True))`.
2. Call `snapshot.observe(desk)` on each committed revision. Call `desk.forget(snapshot.key)` when the document is deleted or access ends.
3. Save `job = desk.assignment(snapshot.key)` before awaiting `desk.submit(snapshot.key, question)`. Handle `Superseded` by discarding the suggestion. Reload the latest authorized row, then call `expected_version(desk, job, latest)` before presenting a suggestion.
4. If the author chooses to save, keep the host's [authorization, lease checks and atomic version guard](https://github.com/VanGong1999/ai-commerical-writing-personalagents/blob/1468c583bcb4045afa3fdbda500c9a448ea2ac0f/services/api/app/routers/projects.py#L581-L660). Pass the reviewed version as `expectedVersion`. Treat a conflict as a reason to compare revisions. Never silently retry with a newer version.

## Feedback

A reply with Python version, mode, counters and any unexpected outcome is enough. An [integration report](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues/new?template=integration.md) is also welcome. Omit manuscripts, IDs, logs and keys.

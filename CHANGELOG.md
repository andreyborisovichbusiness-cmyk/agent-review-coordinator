# Changelog

## 0.2.0

- Run one structured review per step through the optional OpenAI Agents SDK with `--provider agents`. The original Responses adapter and dependency-free local checks remain available.
- Inspect measured callback intervals, dependencies and outcomes in Studio. Replay events, pause or open a saved CLI review locally.
- Compare four reproducible workloads using `agent-coordinator benchmark` or the bilingual Call savings view. Each run checks report equality.
- Review results gain an additive `trace` array. The Agents SDK adapter reports explicit model refusals as `refused`, blocking dependent steps.
- Test both SDKs with simulated HTTP responses and run a local README link check on GitHub Actions.

## 0.1.0

- Coordinate asynchronous reviewers with bounded concurrency, admission control, per-attempt deadlines and an optional invocation budget.
- Share overlapping work and reject stale responses after a revision or ownership change.
- Run a validated workflow with dependent steps, partial failures and structured reports.
- Review plain text and Markdown using local rules in English or Russian. Export reports and workflow plans.
- Connect custom Python agents or explicitly enable the optional OpenAI Responses adapter.

This initial version keeps state in one process. It has no durable job queue or billing controls. The optional provider tests use a simulated HTTP transport.

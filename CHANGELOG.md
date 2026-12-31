# Changelog

## 0.1.0

- Coordinate asynchronous reviewers with bounded concurrency, admission control, per-attempt deadlines and an optional invocation budget.
- Share overlapping work and reject stale responses after a revision or ownership change.
- Run a validated workflow with dependent steps, partial failures and structured reports.
- Review plain text and Markdown using local rules in English or Russian. Export reports and workflow plans.
- Connect custom Python agents or explicitly enable the optional OpenAI Responses adapter.

This initial version keeps state in one process. It has no durable job queue or billing controls. The optional provider tests use a simulated HTTP transport.

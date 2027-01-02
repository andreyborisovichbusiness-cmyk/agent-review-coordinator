# Changelog

## Unreleased

- Check [staged Markdown](docs/guide.md#check-staged-markdown-before-a-commit) locally with the optional `agent-coordinator-links` hook. It checks each distinct Git blob once per invocation and reports the affected paths.
- Review a [single staged README](docs/guide.md#review-the-staged-readme) from a POSIX shell. Thanks to @Murtuza-Chawala (#58).

## 0.3.2

- Open **Three checks** in Replay Lab to see how a missing link report blocks the editor. Restore the check or clarify the date, then step through the result offline. Four saved outcomes are checked against the Python workflow.
- Try the [local link example](docs/guide.md#try-the-local-links-check) to see which Markdown placeholders trigger a finding and what happens to a missing relative file. Thanks to @Murtuza-Chawala (#56).
- Run [the overlap example](examples/request_overlap.py) to compare two simultaneous requests with a later request. Two tests cover the cumulative counts and CLI output. Thanks to @Aaryanvyas (#57).

## 0.3.1

- When a long sentence follows several short ones, the clarity excerpt now shows the beginning of the first flagged sentence. The verdict, line number and 30-word threshold stay the same. An explicit editing marker still takes priority. Thanks to @judelahage (#53).
- Cover ambiguous dates, digit chains and date boundaries in 18 cases. Thanks to @guantalin50-svg (#52).
- Check Russian findings, evidence and suggested edits while preserving reviewer IDs and verdicts. Thanks to @Murtuza-Chawala (#55).
- Exercise timeout, concurrency and Studio port validation without launching a server. Thanks to @Adhithyan411 (#50) and @Murtuza-Chawala (#51).
- Add runnable examples for LangGraph, CrewAI Flow and AutoGen Core, a reusable Markdown check for GitHub Actions, and a scanner for public documentation archives.

## 0.3.0

- Compare delayed replies and duplicate requests in Replay Lab, available on the project site and offline in Studio. Edit a running scenario, scrub its timeline and export a JSON snapshot in either interface language.
- Explain how to save a review report when a workflow plan is selected in Open report. Thanks to @hcyinnn (#39).
- Keep support for existing 0.2 review reports and the Python 3.11+ standard-library installation.

## 0.2.3

- Step through live and saved reviews using the Previous event and Next event buttons. Studio shows both the number and percentage of calls avoided. Thanks to @hcyinnn (#35, #37).
- Keep the first editorial marker visible in a long clarity excerpt. Thanks to @hcyinnn (#32).
- Distinguish missing, repeated and unknown names in `--checks` without echoing user input. Thanks to @Aaryanvyas (#36).
- Start in an empty directory, correct a date and compare two saved reports. Thanks to @Song-d-s (#33).
- Try offline examples for cancelling a single waiter and sharing six counts without report text. Thanks to @hcyinnn (#34, #38).
- Test direct blocker order, mixed CLI outcomes and replaced assignments. Thanks to @Sinchu-xD (#28) and @hcyinnn (#29, #30, #31). The two proposals for blocker ordering covered the same scenario. The suite uses #28.

## 0.2.2

- Keep the first ambiguous date visible in long lines, including across the 140-character excerpt boundary. Thanks to @rishikrrontala-bot (#12).
- Cover piped input with a UTF-8 BOM, exact byte limits and invalid UTF-8 in the CLI regression tests. Thanks to @rajatkolhapure (#14).
- Show direct blockers in plain-text CLI reports. Keep JSON, call counts and exit codes unchanged. Thanks to @Malekabokhatwa (#15).
- Add a runnable offline example of a failed link check and a blocked editor, with instructions for replaying the trace in Studio. Thanks to @Beehtrix (#17).
- Include runnable Crewplane and VanGong examples in the source distribution. The standalone ZIPs remain available with v0.2.1.
- Add a package description, project links, supported Python classifiers and distribution checks for PyPI.

## 0.2.1

- Show the first missing Markdown link destination even on long lines. Preserve the 140-character excerpt and five-line limits. Thanks to @4onv (#4).
- Cover distinct workflow steps with identical reviewer questions. The regression test checks call counts, declaration order and independent traces. Thanks to @victoralejandrobr0882-ux (#5).
- Reveal direct blockers when Studio playback reaches a blocked event. Rewinding hides the cause. Reports without a usable blocker list keep the generic status. Thanks to @victoralejandrobr0882-ux (#6).
- Give the status column more room on small screens so that long labels fit.
- Fix intermittent connection resets on Windows when Studio rejects a POST before reading its body.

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

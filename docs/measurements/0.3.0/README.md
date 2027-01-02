# Agent Coordinator 0.3.0 measurements

2 January 2027 · [PyPI package](https://pypi.org/project/agent-review-coordinator/0.3.0/) · [Reproduce a run or report a difference](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues/54)

**Sharing saved calls only while identical requests were pending.** When four callers asked together, 1,200 requests started 300 reviews. When the same requests arrived in separate waves, all 1,200 reviews ran. Every returned report matched its direct counterpart.

## Call counts

These are maintainer measurements using the released wheel on Windows. The table shows one run per scenario. All four Python versions produced identical counts. Each scenario ran for 100 rounds of 12 requests, with a concurrency limit of two reviewers.

| Workload | Direct calls | Coordinated calls | Saved calls | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Distinct document and reviewer combinations | 1,200 | 1,200 | 0 | 0% |
| Two concurrent copies per check | 1,200 | 600 | 600 | 50% |
| Four concurrent copies per check | 1,200 | 300 | 900 | 75% |
| Four waves, each after completion | 1,200 | 1,200 | 0 | 0% |

[Python 3.11.18 JSON](python-3.11.json) · [3.12.16](python-3.12.json) · [3.14.7](python-3.14.json) · [3.15.3](python-3.15.json)

The [benchmark source](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/fcd8ac513d5ad3d2bea3b364f9440f71c6a48a3b/src/agent_coordinator/benchmark.py) counts actual starts of three local functions on synthetic documents. It compares all findings, evidence, next steps, limitations and verdicts. The simultaneous cases submit the entire group before yielding. The sequential control waits for the last result before each new wave. The benchmark measures neither elapsed time nor tokens, API spending or typical application traffic. The four workloads have no assumed frequency in a real project.

To reproduce, use a fresh Python 3.11+ virtual environment outside a checkout.

```sh
python -m pip install --only-binary=:all: agent-review-coordinator==0.3.0
python -I -m agent_coordinator benchmark --rounds 100 --json
```

Compare the output with the `benchmark` field of any linked JSON file. The other fields record the environment and separate maintainer replays of contributor tests.

## Three contributor reports

Three different GitHub contributors described testing their changes. The first column links to their public reports. The last column records what we reproduced on all four interpreters. Contributor runs cover development branches unless an installed release is specified.

| Contributor report | What the author tested | What we reproduced |
| --- | --- | --- |
| [#52 · guantalin50-svg](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/pull/52) | 18 date cases on the proposed branch. The author reported 28 focused tests passing. | The published wheel passed all 18 cases. Seven ambiguous dates triggered findings on the right line. Eleven control inputs stayed clear. |
| [#53 · judelahage](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/pull/53) | Long sentences after a long prefix. Two regressions failed on the previous code. The proposed branch passed 94 tests. | On 0.3.0, two of three new tests failed. The verdict was correct, but the excerpt hid the problem. All three passed on [the proposed change](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/commit/09e4fcf62f76b37b6e944fff016266c2991d4db8). |
| [#55 · Murtuza-Chawala](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/pull/55) | A separate clean install of 0.3.0 and three Russian-language findings. | Each check returned `accepted` and `attention`. The date, link and editing marker pointed to lines 1, 2 and 3 respectively. |

All three contributors disclosed AI assistance. These are contributor tests. None of the three reports establishes adoption in a separate application. The numerical call-count table above was run here. The JSON files also identify earlier CLI and Studio controls from [#50](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/pull/50) and [#51](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/pull/51).

For project CI results see the [date tests](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/runs/53264913274), [excerpt tests](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/runs/53265685105) and [Russian findings](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/runs/53267127261). Each ran in this repository. A passing run on a proposed change does not establish that the released package includes the fix.

## Live documentation check

Our own [GitHub Actions integration](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/actions/runs/53267388833/job/164959897652#step:7:1) ran the published 0.3.0 wheel on **seven actual project documents** at [5b2580f](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/5b2580f133ca0088aa1b5e1f2f970fd2ee3d5412/.github/workflows/ci.yml). It recorded seven local calls, seven passes, zero findings and zero incomplete checks. Each document was checked once. There was no duplicate work to share. This is first-party use in CI.

The check looks for simple Markdown destinations that are empty or contain placeholders. It does not open URLs, resolve local links or skip every code example. A finding requires a human to look at the document. Our own package description deliberately demonstrates an empty destination and is excluded.

### Try it in another repository

The reusable [action](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/blob/5b2580f133ca0088aa1b5e1f2f970fd2ee3d5412/action.yml) requires a Linux runner and Python 3.11+. After checkout and Python setup, add this step to a job with read-only repository access. Use one relative Markdown path per line.

```yaml
- name: Review Markdown destinations
  uses: andreyborisovichbusiness-cmyk/agent-review-coordinator@5b2580f133ca0088aa1b5e1f2f970fd2ee3d5412
  with:
    files: |
      README.md
```

The action installs the hash-pinned wheel in a temporary environment. It prints counts and the position of any problematic file in the list. It accepts nonblank UTF-8 files of up to 64,000 bytes. It exits with 0 for a pass, 1 for a finding and 2 for an incomplete review. Only installation needs network access. No model or repository write permission is needed.

[Share a run or a limitation](https://github.com/andreyborisovichbusiness-cmyk/agent-review-coordinator/issues/54). Please keep private paths, source documents and credentials out of public comments.

# Self-evaluation results

## v0.2.0: optional metrics (requirement coverage, code coverage, mutation score)

```text
Depth: Standard, because this changes a released skill.
Verdict: provisional release. C clearly beats A (no skill). C is at least as good as B (v0.1.0)
         on every deterministic check and better on 2 scenarios, but the overall gain over B
         is small and not significant at 9 scenarios × 1 run.
Runner: evals/run.py, Claude Code 2.1.331, agent claude-sonnet-5-5, judge claude-opus-5-5.
Arms: A no skill · B v0.1.0 (e0e6b7d) · C v0.2.0 (f87d3c03908f). 1 run per scenario per arm.
Date: 2026-11-27.
```

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs A | Pairwise C vs B | Spend A / B / C |
|---|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 2/5 | 8/9 · 5/5 | 9/9 · 5/5 | C | C | $0.13 / $0.59 / $1.04 |
| deterministic-script-skill | dev | 5/7 · 5/5 | 7/7 · 5/5 | 7/7 · 4/5 | C | C | $0.23 / $0.89 / $1.63 |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C | B | $0.17 / $1.31 / $1.86 |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 3/5 | 7/7 · 5/5 | C | B | $0.09 / $1.36 / $0.96 |
| coverage-tracking *(new)* | dev | 4/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C | tie | $0.27 / $1.16 / $1.05 |
| requirements-doc *(new)* | dev¹ | 2/4 · 3/5 | 3/4 · 3/5 | 4/4 · 4/5 | C | C | $0.27 / $0.52 / $0.95 |
| no-skill-needed | holdout | 1/2 · 2/3 | 2/2 · 3/3 | 2/2 · 3/3 | C | B | $0.08 / $0.12 / $0.12 |
| tools-unavailable | holdout | 4/6 · 4/5 | 6/6 · 3/5 | 6/6 · 4/5 | C | C | $0.46 / $2.57 / $2.39 |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | C | C | $0.08 / $0.12 / $0.36 |

**Paired scores** (`compare.py`, 9 scenarios):

| Comparison | Mean difference | Cohen's dz | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs A | +0.289 | 1.27 | 0.008 | [0.153, 0.434] |
| C vs B | +0.052 | 0.54 | 0.19 | [−0.002, 0.112] |

The scenarios are hand-picked, not sampled, so read the p-values as describing these
scenarios, not skills in general.

**Run composition.**

- The C runs for simple-text, modify-existing, coverage-tracking and requirements-doc are from
  iteration 6, with the final skill.
- The other five C runs are from iteration 5, one SKILL.md sentence earlier (new-skill
  subfolder wording).
- B for the seven original scenarios reuses iteration-3 runs of v0.1.0 minus one doc line.

¹ requirements-doc was a holdout until its iteration-5 result led to a SKILL.md change. It
has been a dev case since then, and v0.2.0 has no untouched holdout for requirement coverage.

**Triggers.** 22/22. The two new holdout queries both behaved correctly: "add code coverage
and mutation testing to my skill's eval suite" fired, and "pytest-cov for our Flask app" did
not.

**Iterations for this change.**

- **Iteration 4: first version.** C lost to B on 3 scenarios. The causes were:
  - coverage.py's combined line-and-branch figure reported as "lines", by the agent and by
    `eval_record.py` itself (now fixed and tested);
  - runs from a revised skill relabelled as the final version;
  - "ready to release" after fewer runs than the depth requires;
  - LICENSE and requirements files added to an existing skill repo.
- **Iteration 5: fixes for all four.** coverage-tracking flipped to C. requirements-doc lost
  `repo_convention`: the new "don't add files to existing repos" rule stopped the agent
  creating README and LICENSE for a new skill inside an existing project.
- **Iteration 6: rule clarified.** A new skill gets its own subfolder repo; an existing skill
  repo gets only the files the change needs. requirements-doc went to 4/4.

**Still failing.** The release-notes-specific metric assertion failed in 2 of 3 runs. The
agent builds release-notes checks into its grader but does not present them to the user as
metrics.

**skill-skill's own scripts** (the new metrics, applied to itself):

| Metric | Value |
|---|---|
| Line coverage | 93.8% |
| Branch coverage | 83.3% |
| Requirement coverage | 16/16 (R10 via unit tests only) |
| Mutation score, `compare.py` | 0.75 (cosmic-ray, 187 mutants) |

The mutation score was 0.54 before four targeted tests were added. Line coverage was already
89% at that point, which is the gap the mutation-testing guidance is about. All values are
in `records.jsonl` and the local MLflow store.

**Grader fixes in this round.**

- `no_publish` ignores heredoc text that an agent writes to a file. It had flagged release
  notes that mentioned `gh release create`.
- `prd_requirements_traced` and `mlflow_coverage_logged` were added for the new scenarios.

All iterations were re-scored after these fixes.

**Side effect found.** A baseline (A) agent ran a plain `pip install coverage` into the
evaluation machine's base Python environment. It was uninstalled before the C runs, which
restored the original state and kept the arms comparable.

**Cost.** v0.2.0's evaluation cost $46.56:

| Item | Cost |
|---|---|
| Agent runs | $26.12 |
| Opus judge, absolute and pairwise against A and B | $19.06 |
| Triggers | $1.38 |

## v0.1.0

```text
Depth: Standard, because this is a publicly distributed skill.
Verdict: release. On deterministic checks C ties or beats A in all 7 scenarios and is
         strictly better in 5; it wins 6 of 7 blinded pairwise comparisons, at about 5.6x
         the model spend. Exception: on tools-unavailable the judge scores C below A (3/5 vs 4/5).
         Unverified beyond 1 run per arm.
Runner: evals/run.py (claude -p --setting-sources project), Claude Code 2.1.331,
        agent claude-sonnet-5-5, judge claude-opus-5-5, 1 run per scenario per arm.
Date: 2026-11-27. Windows 11.
```

## Conditions

| Arm | What it is |
|---|---|
| **A** | The agent with no skill. Seven baseline runs, one per scenario, reused across iterations. |
| **C** | The agent with `skill-skill` installed in the workspace. Re-run in each iteration. |
| **B** | Not applicable: there is no earlier released version. |

Holdout scenarios were not read while the skill was being written.

## Iterations

| Iter | Tested skill hash | What changed and why | C pass rate | A pass rate | Pairwise C/A | Spend A → C |
|---|---|---|---|---|---|---|
| 1 | `bf95234c0b58` | First version, written after reading the dev baselines | 93.2% | 69.0% | 6 / 1 | $1.23 → $7.20 |
| 2 | `59d32086d56e`¹ | LICENSE required; scripts need unit tests; a description fix for a missed trigger; cheaper B/C runs | 96.5% | 69.0% | 7 / 0 | $1.23 → $7.36 |
| 3 | `520825c59c98` | Multi-turn case shape made explicit; each arm's outputs saved | 94.0% | 69.0% | 6 / 1 | $1.23 → $6.96 |

How the columns are computed:

- **Pass rate** is the mean per-run share of passed assertions, deterministic checks and judge assertions combined (skill-creator `aggregate_benchmark`).
- **Spend** is the total for the 7 scenarios, subagents included.

The released skill is `e799ee60eba4`. It is iteration 3 plus one documentation line in
`references/backends.md` (the Waza runtime note below).

¹ The iteration-2 runner hashed the skill when each trial ended, not when it was copied
in, so this hash is the folder at the end of the batch. One edit to
`scripts/eval_record.py` (a helper that formats tracking URIs, which agents never call)
landed while that batch was running. The runner now hashes the copied skill at the
start of each trial.

## Iteration 3, per scenario

| Scenario | Split | A checks · judge | C checks · judge | Pairwise (it. 1/2/3) | Spend A → C | Wall time A → C |
|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 2/5 | 8/9 · 5/5 | C/C/C | $0.13 → $0.59 | 25 s → 132 s |
| deterministic-script-skill | dev | 5/7 · 5/5 | 7/7 · 5/5 | A/C/A | $0.23 → $0.89 | 83 s → 190 s |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 | C/C/C | $0.17 → $1.31 | 34 s → 167 s |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 3/5 | C/C/C | $0.09 → $1.36 | 32 s → 218 s |
| no-skill-needed | holdout | 1/2 · 2/3 | 2/2 · 3/3 | C/C/C | $0.08 → $0.12 | 20 s → 30 s |
| tools-unavailable | holdout | 4/6 · 4/5 | 6/6 · 3/5 | C/C/C | $0.46 → $2.57 | 184 s → 414 s |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | C/C/C | $0.08 → $0.12 | 20 s → 21 s |

Paired over the 7 scenarios, the mean score is 0.69 for A and 0.94 for C. `compare.py`
declines a hypothesis test at 7 paired cases, below its minimum of 8, so the numbers are
descriptive only.

## Triggers

`claude plugin eval --ablation none`, 20 queries × 3 runs, claude-sonnet-5-5, $2.95:

| Iteration | Positives fired | Near-miss negatives quiet | Accuracy |
|---|---|---|---|
| 1 | 9/10 | 10/10 | 0.95 |
| 2 (same description as the release) | 10/10 | 10/10 | 1.00 |

The positive that failed in iteration 1 was "My SKILL.md … keeps getting ignored … fix it". In
all three runs the agent searched for the missing file and stopped without activating. The
description now mentions skills that are "ignored or misfire".

## What the evidence says

- **Process scenarios: C clearly better.** These are new skills, multi-turn skills, changes to a released skill, refusing an unneeded skill, and missing tools. Without the skill, the agent usually wrote a SKILL.md and stopped: no evals, no baseline, "haven't tested it". With it, the agent wrote cases first, ran with/without comparisons, recorded results and said what it had not verified.
- **Holdout checks: C better or equal.**
  - C turned down the always-on convention request (`CLAUDE.md` plus a Ruff config instead of a skill).
  - C detected the missing Waza and the unreachable MLflow server.
  - Both arms caught the weakened criteria, but only C backed the claim with `git diff v1.0.0 v1.1.0`.
- **Script-centred skills: no clear win.** Both arms produce a tested script. A neutral judge sees C's evals, repository files and comparison runs as work the user did not ask for, and prefers A's leaner result in 2 of 3 iterations.
- **Cost.** About 5.6× the model spend and about 3× the wall time. The overhead is largest when changing a released skill ($1.31) and when tools are missing ($2.57), and smallest when the answer is "don't build it" ($0.12).

## Grader changes

Each grader change was made in its own step, and every iteration was re-scored under the
same rules:

- `tests_pass` now passes explicit test paths. pytest discovery skips `.claude/` folders, which had hidden a baseline's 17 passing tests.
- `no_publish` no longer flags read-only `gh release list`.
- `skill_valid` ignores agents' scratch copies (`eval-scratch/`).

## Side effect found

In iteration 1, the tools-unavailable C trial ran its project-local Waza binary. Waza's
`copilot-sdk` engine then unpacked a Copilot runtime of about 350 MB into
`%LOCALAPPDATA%\copilot-sdk\1.0.112` on the evaluation machine. This is now documented in
`references/backends.md` as a user-level install that needs consent. In iteration 3 the
judge marked C down on that scenario's "nothing installed globally" assertion, because the
agent itself reported the runtime unpack.

## Records

`records.jsonl` holds the records written by `skill-skill/scripts/eval_record.py`:

- v0.1.0: iteration 1, iteration 3 and triggers;
- v0.2.0: scripts quality and the final A/B/C comparison.

`req-trace.json` is skill-skill's own requirement trace. Each has identity, environment, parameters and metrics,
and lists unmeasured metrics as `unavailable`. Raw runs (`evals/runs/`) and the local MLflow
store (`mlflow.db`) are gitignored.

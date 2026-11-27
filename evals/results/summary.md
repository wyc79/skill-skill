# Self-evaluation results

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

`records.jsonl` holds the iteration-1, iteration-3 and trigger records written by
`skill-skill/scripts/eval_record.py`. Each has identity, environment, parameters and metrics,
and lists unmeasured metrics as `unavailable`. Raw runs (`evals/runs/`) and the local MLflow
store (`mlflow.db`) are gitignored.

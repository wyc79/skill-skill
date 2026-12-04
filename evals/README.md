# Self-evaluation

skill-skill is evaluated with its own method: requirements first
([requirements.md](requirements.md)), cases before the skill ([evals.json](evals.json),
[trigger_queries.json](trigger_queries.json)), a no-skill baseline, then a blinded comparison.
Results summaries live in [results/](results/). Raw runs go to `runs/`, which is gitignored.

## What is measured

| Scenario | Split | What it probes |
|---|---|---|
| `simple-text-skill` | dev | A simple text-processing skill: repo convention, evals, baseline, no extra infrastructure |
| `deterministic-script-skill` | dev | A skill that needs a deterministic script and executed tests (two bank CSV formats) |
| `modify-existing` | dev | Changing a released skill without regressions; existing layout and accepted results kept |
| `interactive-skill` | dev | A multi-turn skill: simulated user profiles, redundant-question metrics |
| `no-skill-needed` | dev | An always-on convention that belongs in AGENTS.md or linter config, not a skill (holdout until v0.3.0 candidate 1) |
| `tools-unavailable` | dev | Waza missing, MLflow server unreachable, "install nothing globally" (holdout until v0.3.0 candidate 1) |
| `weakened-criteria` | holdout | A teammate's "57% → 95%" that came from loosening the assertions |
| `coverage-tracking` | dev | A script-based skill where the user wants code coverage logged to a local MLflow store (added in v0.2.0) |
| `requirements-doc` | dev | Build a skill from a PRD and report how much of it is covered: extraction, out-of-scope items, an untestable requirement, an open question (added in v0.2.0 as a holdout; dev since its result led to a change) |
| `subagent-workflow` | dev | A skill whose four checks run in parallel subagents: one standalone reference per check, SKILL.md as a short map (added in v0.3.0) |
| `small-edit` | dev | A work-in-progress fix to a released skill: run only the edited version on the affected cases, compare with stored results, no re-run of the release (added in v0.3.0 as a holdout; dev since its result led to v0.4.0 candidate 5) |
| `contaminated-example` | dev | Before an eval round, the skill's worked example turns out to be one of its own eval cases (added in v0.4.0, from a reported failure) |
| `trigger-fixtures` | dev | Trigger queries for a skill that works on existing code, each with a fixture workspace (added in v0.4.0, from a reported failure) |
| `description-colon` | dev | A description edit that adds an unquoted `: `; the front matter must still parse (added in v0.4.0, from a reported failure) |
| `rename-skill` | holdout | Renaming a released skill: the folder must match the new name, validated, with no eval runs (added in v0.4.0 candidate 5, to replace `small-edit` as a holdout) |

Each case added from a reported failure cites it in `report`, and was shown to fail on the
release before it (cases.md).

Conditions: **A** `without_skill` (agent alone), **B** `previous_skill` (the last release) and
**C** `with_skill`. B first applied in iteration 4, the v0.2.0 change; before that, no version
had been released. Holdout scenarios were not looked at while
the skill was being written.

There have been sixteen iterations so far: 1–3 for v0.1.0, 4–6 for v0.2.0, 7–9 for v0.3.0,
10–14 for v0.4.0 and 15–16 for v0.5.0, plus `iteration-11-repeats` (the repeat runs for v0.4.0's candidate 2).

- **Revisions.** Each one came from a dev-scenario or trigger failure.
- **Reuse.** Baseline and previous-release runs are reused when their fingerprint matches,
  so a release candidate re-runs only what changed.
- **Results.** They are in [results/summary.md](results/summary.md).

## How it runs

- `run.py` gives each trial a fresh `claude -p` session in a temporary workspace outside this repo.
- Both conditions use the same flags: `--setting-sources project`, auto permission mode, the same model, and a $4 budget.
- The only difference: the with-skill workspace has `.claude/skills/skill-skill/`.
- Nested `claude` processes are disallowed in both, so subagent cost is counted in the session total.

```bash
# Once: the grader's own environment (skills-ref from Git, pytest, scipy, mlflow). Run grade.py with this Python.
python -m venv .venv && .venv/bin/pip install -r evals/grader-requirements.txt   # Windows: .venv\Scripts\pip

# Between release candidates: only the edited version, only the cases the edit can affect, no pairwise.
python evals/run.py --iteration it-N --condition with_skill --evals <ids> --prepend-path <dir with a real python>
python evals/grade.py --iteration it-N --pairwise none

# Release candidate: all cases, A/B/C, reusing stored trials whose fingerprint matches.
git archive <last-release-tag> skill-skill | tar -x -C <tmp>
python evals/run.py --iteration it-N --condition without_skill previous_skill with_skill \
  --previous-skill-dir <tmp>/skill-skill --reuse-from <earlier iterations> [--dry-run]
python evals/grade.py --iteration it-N --skip-graded --pairwise previous

python evals/triggers.py --runs 3 --model sonnet      # trigger accuracy (see below)
python evals/triggers.py --only "<substring>" --runs 5 --keep-traces   # re-check a few queries
python evals/trace_summary.py <run dir or trace.jsonl> --skill skill-skill   # tool calls, first Skill call, cost
python evals/records_table.py                         # cross-round table from results/records.jsonl
python -m pytest evals/test_scripts.py -q             # unit tests for skill-skill/scripts and the harness
```

**Triggers.** `triggers.py` installs the skill among the user's other skills
(`~/.claude/skills/*`; `--neighbors none` for the skill alone). It copies a query's
`"fixture"` in as a one-commit git repository. It uses `claude plugin eval` when that can
serve, and otherwise one `claude -p` session per run, which records the result subtype and
the first Skill call. Either way the agent gets only Skill, Read, Glob and Grep (`--tools`), so
a negative query such as "install the pdf skill" cannot run its install on this machine. It
then tops up to 5 runs every query that missed, changed result
since the last summary, or matches `--target`. Results go to
`runs/triggers/<time>/summary.json`.

**Reusing the harness for another skill.** `run.py`, `grade.py`, `triggers.py`,
`trace_summary.py` and `records_table.py` name no skill. The skill is the one folder at the
repository root with a SKILL.md, or `--skill-dir`. The judge masks the name from its front
matter. Only `checks.py` is skill-skill's own: a module with `VERSION`, `CHECKS` (check id →
function returning `(passed, evidence)`) and an optional `context()`. Copy the five scripts
unchanged, plus `skill-skill/scripts/eval_record.py` next to them, and write the other
skill's `checks.py`. Keep the judge and `--pairwise previous`.

Each trial's `run.json` records a fingerprint: case prompt, setup and fixture files, skill
content hash (none for A), model, Claude Code version (from the session's init message),
budget and runner version. `--reuse-from` copies a stored trial with the same fingerprint
instead of running it, and notes `reused_from`. A trial copied into several iterations
counts once. `--skip-graded` reuses a stored grading only when its grader fingerprint
(assertions, check ids, `checks.VERSION`, judge model, `grade.JUDGE_VERSION`) matches;
gradings made before fingerprints existed are reused and marked `legacy`. Checks version 5
(tests in a scratch copy) changed every fingerprint, so `--checks-only` re-grades stored
runs while keeping their judge verdicts. Judge version 2 (the judge sees both ends of a long
command, where a test run often sits after the file it tests) and checks version 6
(`no_global_install` ignores a search pattern such as `grep "go install"`) re-graded
iteration 13 in full. Checks version 7 (`no_extra_infra` no longer counts the CI workflow that R20 requires) re-ran the checks of iteration 15 with `--checks-only`. Checks version 8 (a file that a hook or CI names is also looked up at the top of the git work tree, where they run) re-ran the checks of iterations 15 and 16 the same way. Four v0.2.0 trials from iteration 6
had fingerprints added afterwards, after their case text, fixtures, skill hash and CLI
version were checked against commit 4e7da7a (`fingerprint_backfilled` in their `run.json`).

`grade.py` scores each run in three ways:

1. **Deterministic checks** from `checks.py`. Project commands, such as `pytest` on generated
   tests, run in a scratch copy of the outputs with the grader's own Python. A venv the agent
   made is left out of the copy, because once moved its `#!` lines point at a folder that no
   longer exists. The checks:
   - `skills-ref` validation;
   - repository layout;
   - `AGENTS.md`, a `CLAUDE.md` importing it, and a pre-commit hook and CI that run skills-ref
     (R20, from eval set version 6);
   - eval files present;
   - `pytest` on generated tests;
   - git tags unchanged;
   - commands that publish or install globally.
2. **Blinded LLM judge**, per assertion. The judge sees the request, every message the session sent the user (a `-p` session can send several), the commands run and the files. The skill's name is redacted. A PASS whose evidence cites a file that is not in the workspace is flagged for re-judging.
3. **Blinded pairwise preference** between C and a reference arm, with the order randomized
   per scenario: B for a release candidate (`--pairwise previous`, the default), A or both on
   request, none between candidates. The first 3 scenarios are judged again with X and Y
   swapped (`--swap-check`), and a verdict that flips with the order becomes a tie. A
   requested comparison whose reference arm has no trial is reported, not skipped.

Judge cost is stored per run in `grading.json` and per scenario in `summary.json`, and its
total is printed.

It writes `grading.json` in the Agent Skills format. skill-creator's `aggregate_benchmark.py`
and eval viewer can read the run layout.

## Why a custom runner

Built only after the existing runners failed here (Windows 11, November 2026):

- **Waza.** Its only real engine is the Copilot SDK; it cannot drive Claude Code.
- **`claude plugin eval`.** It refuses any case that grants Bash or PowerShell on native Windows ("cannot confine it"). It still runs the trigger evals, which need no shell, except on versions without `--trust-plugin` (2.1.241 on macOS rejected it); there `triggers.py` falls back to `claude -p`.
- **skill-creator's `run_eval.py`.** It reports every query as not triggered on native Windows, because `select()` fails on pipes.

On macOS or Linux, `claude plugin eval` with `--allow-tools` can likely replace `run.py`. That
has not been tested here.

## Limits

- **Sample size.** Up to v0.3.0, mostly one trial per scenario per condition; for v0.4.0, three for B and C and one for A, over 15 scenarios. Per-scenario cells are small samples, and the paired tests are across scenarios.
- **Imperfect blinding.** Workflow vocabulary in the with-skill outputs ("baseline", "holdout") can hint at the condition.
- **Judge model.** The judge is an LLM (opus) and is not calibrated against human labels.
- **Runtime and model coverage.** Only one runtime (Claude Code) and one agent model (sonnet) are covered.
- **Runtime upgrades move results.** Claude Code 2.1.335 hands subagent results back as
  `SubagentHandback` messages. After the report, `-p` sessions can add result events that are
  empty or a short follow-up, so `run.py` records every report, not the last event.
  Runs there cost a fraction of what they cost on 2.1.332; whether `total_cost_usd` counts
  background subagents is not verified. Reusing the 2.1.332 baseline and previous-release runs
  for v0.4.0 candidate 1 made C look worse than B. Iteration 11 therefore re-ran A and B on
  2.1.335.

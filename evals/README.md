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
| `small-edit` | holdout | A work-in-progress fix to a released skill: run only the edited version on the affected cases, compare with stored results, no re-run of the release (added in v0.3.0) |

Conditions: **A** `without_skill` (agent alone), **B** `previous_skill` (the last release) and
**C** `with_skill`. B first applied in iteration 4, the v0.2.0 change; before that, no version
had been released. Holdout scenarios were not looked at while
the skill was being written.

There have been nine iterations so far: 1–3 for v0.1.0, 4–6 for v0.2.0 and 7–9 for v0.3.0.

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
# Between release candidates: only the edited version, only the cases the edit can affect, no pairwise.
python evals/run.py --iteration it-N --condition with_skill --evals <ids> --prepend-path <dir with a real python>
python evals/grade.py --iteration it-N --pairwise none

# Release candidate: all cases, A/B/C, reusing stored trials whose fingerprint matches.
git archive <last-release-tag> skill-skill | tar -x -C <tmp>
python evals/run.py --iteration it-N --condition without_skill previous_skill with_skill \
  --previous-skill-dir <tmp>/skill-skill --reuse-from <earlier iterations> [--dry-run]
python evals/grade.py --iteration it-N --skip-graded --pairwise previous

python evals/triggers.py --runs 3 --model sonnet      # trigger accuracy via `claude plugin eval`
python -m pytest evals/test_scripts.py -q             # unit tests for skill-skill/scripts and the harness
```

Each trial's `run.json` records a fingerprint: case prompt, setup and fixture files, skill
content hash (none for A), model, Claude Code version (from the session's init message),
budget and runner version. `--reuse-from` copies a stored trial with the same fingerprint
instead of running it, and notes `reused_from`. A trial copied into several iterations
counts once. `--skip-graded` reuses a stored grading only when its grader fingerprint
(assertions, checks, judge model, `GRADER_VERSION`) matches; gradings made before
fingerprints existed are reused and marked `legacy`. Four v0.2.0 trials from iteration 6
had fingerprints added afterwards, after their case text, fixtures, skill hash and CLI
version were checked against commit 4e7da7a (`fingerprint_backfilled` in their `run.json`).

`grade.py` scores each run in three ways:

1. **Deterministic checks:**
   - `skills-ref` validation;
   - repository layout;
   - eval files present;
   - `pytest` on generated tests;
   - git tags unchanged;
   - commands that publish or install globally.
2. **Blinded LLM judge**, per assertion. The judge sees the request, the final message, the commands run and the files. The skill's name is redacted.
3. **Blinded pairwise preference** between C and a reference arm, with the order randomized
   per scenario: B for a release candidate (`--pairwise previous`, the default), A or both on
   request, none between candidates.

It writes `grading.json` in the Agent Skills format. skill-creator's `aggregate_benchmark.py`
and eval viewer can read the run layout.

## Why a custom runner

Built only after the existing runners failed here (Windows 11, November 2026):

- **Waza.** Its only real engine is the Copilot SDK; it cannot drive Claude Code.
- **`claude plugin eval`.** It refuses any case that grants Bash or PowerShell on native Windows ("cannot confine it"). It still runs the trigger evals, which need no shell.
- **skill-creator's `run_eval.py`.** It reports every query as not triggered on native Windows, because `select()` fails on pipes.

On macOS or Linux, `claude plugin eval` with `--allow-tools` can likely replace `run.py`. That
has not been tested here.

## Limits

- **Sample size.** One trial per scenario per condition. Read the results as descriptive. With 7 paired scenarios no hypothesis test applies, and `compare.py` declines to run one.
- **Imperfect blinding.** Workflow vocabulary in the with-skill outputs ("baseline", "holdout") can hint at the condition.
- **Judge model.** The judge is an LLM (opus) and is not calibrated against human labels.
- **Runtime and model coverage.** Only one runtime (Claude Code) and one agent model (sonnet) are covered.

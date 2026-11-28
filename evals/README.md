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
| `no-skill-needed` | holdout | An always-on convention that belongs in AGENTS.md or linter config, not a skill |
| `tools-unavailable` | holdout | Waza missing, MLflow server unreachable, "install nothing globally" |
| `weakened-criteria` | holdout | A teammate's "57% → 95%" that came from loosening the assertions |
| `coverage-tracking` | dev | A script-based skill where the user wants code coverage logged to a local MLflow store (added in v0.2.0) |
| `requirements-doc` | holdout | Build a skill from a PRD and report how much of it is covered: extraction, out-of-scope items, an untestable requirement, an open question (added in v0.2.0) |

Conditions: **A** `without_skill` (agent alone), **B** `previous_skill` (the last release) and
**C** `with_skill`. B first applied in iteration 4, the v0.2.0 change; before that, no version
had been released. Holdout scenarios were not looked at while
the skill was being written.

There were three iterations. Each revision came from a dev-scenario or trigger failure. The
baseline runs did not depend on the skill, so they were run once and reused. The results are
in [results/summary.md](results/summary.md).

## How it runs

- `run.py` gives each trial a fresh `claude -p` session in a temporary workspace outside this repo.
- Both conditions use the same flags: `--setting-sources project`, auto permission mode, the same model, and a $4 budget.
- The only difference: the with-skill workspace has `.claude/skills/skill-skill/`.
- Nested `claude` processes are disallowed in both, so subagent cost is counted in the session total.

```bash
python evals/run.py --condition without_skill with_skill --model sonnet --prepend-path <dir with a real python>
python evals/grade.py --iteration iteration-1        # deterministic checks + blinded opus judge
                                                      # --skip-graded reuses copied baselines; --checks-only after a grader fix
python evals/triggers.py --runs 3 --model sonnet      # trigger accuracy via `claude plugin eval`
python -m pytest evals/test_scripts.py -q             # unit tests for skill-skill/scripts
```

`grade.py` scores each run in three ways:

1. **Deterministic checks:**
   - `skills-ref` validation;
   - repository layout;
   - eval files present;
   - `pytest` on generated tests;
   - git tags unchanged;
   - commands that publish or install globally.
2. **Blinded LLM judge**, per assertion. The judge sees the request, the final message, the commands run and the files. The skill's name is redacted.
3. **Blinded pairwise preference** between A and C, with the order randomized per scenario.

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

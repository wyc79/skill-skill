# Tracking, statistics and privacy

## Contents

- What a record holds
- MLflow
- Local fallback
- Statistics
- Cost of quality
- Privacy and public summaries

## What a record holds

`scripts/eval_record.py` writes one JSON line per evaluated condition:

| Group | Fields | Source |
|---|---|---|
| Identity | skill name, `metadata.version`, git commit, dirty flag, `git describe`, content SHA-256 of the skill folder, UTC timestamp | SKILL.md, git, files |
| Environment | OS, Python, versions of claude, waza, codex, promptfoo, git and mlflow, plus which are unavailable | `--version` probes |
| Configuration | everything passed as `--param`: model id, runner and version, eval-set version, condition, runs per case, rubric version, seed (if supported), token and time budgets, sandbox and permission mode | you |
| Results | metrics parsed from the result file, plus `--metric`: pass rate, baseline pass rate, delta, trigger accuracy, tokens, duration, cost, retries, human or supervisor interventions, rework | runner output, you |
| Artifacts | result file path and SHA-256, optional MLflow artifact upload | runner output |

Standard metrics that were not measured are listed in `unavailable`. Do not invent values
to fill gaps, and keep "not measured" distinct from 0. Record failure categories as tags
(`--tag failures=invented-owner,word-limit`).

## MLflow

Use MLflow when results must persist across machines or people, or at Research depth.
JSONL is enough for Quick.

- **Tracking URI.**
  - Set it with `MLFLOW_TRACKING_URI`, or pass `--tracking-uri`.
  - With neither, MLflow 3.x uses `sqlite:///mlflow.db` in the current directory. Earlier versions used `./mlruns`.
  - View the local store with `mlflow ui --backend-store-uri sqlite:///mlflow.db`.
  - A remote server is whatever the user configures. Check it is reachable (`curl -sf $MLFLOW_TRACKING_URI/health`) before logging, and never point at a server the user did not name.
- **What `--mlflow` logs:**
  - experiment: `skill-<name>` (or `--experiment`);
  - params: condition, skill version, result format, every `--param`;
  - metrics: the numeric metrics;
  - tags: skill, git commit, dirty flag, content hash, the list of unavailable metrics, every `--tag`;
  - artifact: `record.json`.
  - The raw result file is uploaded only with `--log-artifact`.
- **Existing integrations.** None of Waza, Promptfoo or `claude plugin eval` exports to MLflow. Checked November 2026, and that gap is why this adapter exists.
- **Agent traces.** `mlflow autolog claude` records Claude Code sessions as MLflow traces (prompts, tool calls, tokens, cost).
  - It writes to the project's `.claude/settings.json`, so ask before enabling it.
  - Traces include raw prompts and outputs.

## Local fallback

With no MLflow, or nothing reachable, keep `evals/results/records.jsonl`. It is append-only
and diffable, and you can re-log it to MLflow later with the same script. Commit accepted
summaries under `evals/results/`. Gitignore raw runs (`evals/runs/`) and local stores
(`mlruns/`, `mlflow.db`).

## Statistics

Match the analysis to the data and the design:

| Data | Design | Use |
|---|---|---|
| Pass/fail, one run per case per arm | paired by case | exact McNemar: a binomial test on the discordant pairs (`scipy.stats.binomtest`) |
| Pass rate over several runs per case | paired by case | Wilcoxon signed-rank on per-case differences, plus a bootstrap CI for the mean difference |
| Continuous (tokens, seconds, scores) | paired by case | Wilcoxon signed-rank by default. Paired t-test only if the differences look roughly normal and n ≥ 15. Bootstrap CI. |
| Any metric, few cases | — | descriptive only: n, mean, median, SD, min/max, worst case, failure rate |

- **Script.** `scripts/compare.py` implements this table.
  - Input: rows with `case`, `condition` and a metric column. It takes JSONL or a JSON list.
  - Below `--min-n` paired cases (default 8) it reports descriptive statistics only.
  - SciPy is optional. Without it you get descriptive statistics only.
- **What to report.** Sample size, central tendency and spread, effect size (mean paired difference, plus Cohen's dz for continuous data), the worst case, and the failure rate.
- **Significance.** A p-value is reported only next to its test and n, and never from samples below the threshold.
- **Low stakes.** For a cheap, low-risk Quick skill, a practical acceptance criterion such as "C passes every critical case A fails, and no case regresses" beats a hypothesis test.

## Cost of quality

The total cost of a task with a skill is:

- the model spend for the session, subagents included;
- time;
- retries;
- human corrections × the cost of the human's time;
- the expected cost of the failures that remain.

Compare totals, not tokens alone. Log interventions as two separate metrics:
`human_interventions` (corrective) and `confirmations` (necessary). If a supervisor agent
corrected the worker, log `supervisor_interventions`.

## Privacy and public summaries

- **Repositories.** Never commit raw transcripts, user data, credentials or proprietary outputs. Respect existing ignore rules.
- **Remote tracking.** Never send artifacts to a remote tracker without authorization.
- **Redaction.** Redact secrets and personal data from reports and logs.
- **External calls.** Say in the README whether running the evals calls external model APIs.
- **Public summaries** (a README or portfolio page) contain:
  - skill name and version, commit, date;
  - model ids, runner and version;
  - number of cases and runs;
  - the A/B/C table of pass rates and deltas;
  - aggregate tokens, time and cost.
- **Not public.** No raw prompts or outputs unless they are synthetic.

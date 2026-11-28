# Optional metrics

Pass rate, trigger accuracy, cost and time are always measured. The metrics below are
optional, and the user decides which to run. None of them replaces executing the tests.

## Menu

| Metric | Answers | Default (Quick / Standard / Research) | Cost | How |
|---|---|---|---|---|
| Requirement coverage | Is every requirement tested? | if a requirements doc exists / on / on | minutes | [metric-requirements.md](metric-requirements.md) |
| Code coverage | Which lines and branches of the bundled scripts do the tests run? | off / on if the skill has scripts / on | seconds | [metric-coverage.md](metric-coverage.md) |
| Mutation score | Would the tests catch a bug in the scripts? | off / offer if the skill has scripts / on if it has scripts | minutes to hours | [metric-mutation.md](metric-mutation.md) |
| Skill-specific | Does the output do its job? | propose 1–3 at every depth | varies | below |

- **Choosing.** Show the user this menu with your recommendation, and let them switch items
  on or off. If they cannot answer, use the defaults and say which you used. Read a
  metric's file only when it is switched on.
- **Not run.** A metric that was not run is `unavailable` in the record, not 0.
- **Thresholds.** They are optional. When the user sets one, write it down before the run,
  never after seeing the number.

## Skill-specific metrics

Generic metrics miss what makes a particular skill good. Propose one to three metrics that
fit the skill, say how each is measured, and let the user choose.

| Skill type | Example metric | Measured by |
|---|---|---|
| Reviewer or linter (code, SQL, docs) | Precision and recall of findings on seeded issues | Seeded fixtures with a known answer key |
| Extractor or summarizer | Field-level accuracy; count of invented facts | Deterministic comparison with expected fields; a judge for invented facts |
| Generator (code, config, docs) | Share of outputs that build, run and pass tests | Execution |
| Converter or normalizer | Exact-match rate against golden files | Diff |
| Interactive | Redundant-question rate; required facts collected | Simulated-user transcripts |
| Release notes or changelog | Share of commits in the right group; breaking changes listed first | A fixture repo with a known answer |

## Recording

Pass the result files to `eval_record.py`. It reads coverage.py JSON, Cobertura XML and
`req_trace.py` reports, as well as Waza, `claude plugin eval` and `benchmark.json` results.

```bash
python scripts/eval_record.py --skill <skill-dir> --condition current \
  --results evals/runs/waza.json --results evals/runs/coverage.xml --results evals/results/req-trace.json \
  --metric mutation_score=0.86 --mlflow
```

With `--mlflow`, every metric lands in the same MLflow run, where each can be compared
across runs: `code_coverage`, `branch_coverage`, `requirement_coverage`, `mutation_score`
and the pass rates.

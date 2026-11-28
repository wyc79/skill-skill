# Optional metrics

Beyond pass rate, trigger accuracy and cost, three general metrics are available on
request. The user decides which to run. None of them replaces executing the tests.

## Contents

- Choosing metrics
- Requirement coverage
- Code coverage
- Mutation score
- Skill-specific metrics
- Recording

Tools are marked **run** (executed on Windows 11, Python 3.13, November 2026), **source**
(read in docs or help output, not run here), or *example* (well-known tool, not checked
here; confirm its docs first).

## Choosing metrics

| Metric | Answers | Default (Quick / Standard / Research) | Cost |
|---|---|---|---|
| Requirement coverage | Is every requirement tested? | if a requirements doc exists / on / on | minutes |
| Code coverage | Which lines and branches of the bundled scripts do tests run? | off / on if the skill has scripts / on | seconds |
| Mutation score | Would the tests catch a bug in the scripts? | off / offer if the skill has scripts / on if it has scripts | minutes to hours |
| Skill-specific | Does the output do its job? (see below) | propose 1–3 / propose 1–3 / propose 1–3 | varies |

Show the user this menu with your recommendation, and let them turn items on or off. If
they cannot answer, use the defaults and say which you used. A metric that was not run is
`unavailable` in the record, not 0. Thresholds are optional. When the user sets one, write
it down before the run, never after seeing the number.

## Requirement coverage

**Extraction.** When the requirements come from a document (PRD, issue, spec):

- Give each requirement an ID. Keep the document's own IDs when it has them.
- Cite where each one came from (section, heading or line).
- List out-of-scope items under an "Out of scope" heading.
- Flag what cannot be tested as written ("short and readable") and propose a measurable
  version for the user to confirm.
- List open questions instead of deciding them.

The citations let the user or an independent judge check that the extraction is complete
against the document.

**Linking.** Each eval case lists the requirements it checks: `"requirements": ["REQ-3", "REQ-4"]`.
Unit tests count when they name the ID in the test name or docstring.

**Measuring** (**run**):

```bash
python scripts/req_trace.py --requirements evals/requirements.md --evals evals/evals.json \
  --tests "tests/*.py" --out evals/results/req-trace.json
```

The report gives:

- `requirement_coverage`: in-scope requirements linked to at least one case or test;
- `uncovered`: the IDs with no test;
- `out_of_scope`;
- `unknown_ids`: referenced but never defined;
- `cases_without_requirements`.

With `--case-results results.json` (`{"case-id": true|false}`), it also reports
`requirement_coverage_verified` (every linked case passed) and `failing`.

**Waza** (**run**, offline). For trigger coverage of a skill, `waza spec verify <skill-dir>
<eval.yaml> [--fail]` checks whether the eval tasks exercise the description's "USE FOR"
and "DO NOT USE FOR" triggers. It covers only the skill's own triggers, not an external
requirements document.

## Code coverage

Measure the tests of bundled scripts, or of code the skill generates when the user wants
that. Coverage shows what the tests never run. It does not show that the tested code is
correct.

**Python** (**run**: coverage 7.17.5, pytest-cov 7.1.0, installed in a venv):

```bash
python -m venv .venv && .venv/bin/pip install pytest pytest-cov    # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest tests/ --cov=<skill>/scripts --cov-branch \
  --cov-report=term --cov-report=json:evals/runs/coverage.json --cov-report=xml:evals/runs/coverage.xml
```

**Report line and branch coverage separately** (**run**). With `--cov-branch`, coverage.py's
headline percentage, and `totals.percent_covered` in its JSON, combine lines and
branches. Line coverage is `totals.percent_statements_covered`, and Cobertura XML gives
`line-rate` and `branch-rate`. `eval_record.py` records `code_coverage` (lines),
`branch_coverage` and `combined_coverage`.

**Pitfall** (**run**). Code that tests start as a subprocess (`subprocess.run([sys.executable,
"scripts/x.py"])`) is not measured by default. In one run it showed 0% for a script whose
tests passed. Fix it with a coverage config, then pass `--cov --cov-config=<file>`:

```ini
[run]
branch = True
patch = subprocess
source = <skill>/scripts
```

The data file `.coverage` lands in the working directory; gitignore it.

**Other languages** (*examples*): c8 or nyc for JavaScript, JaCoCo for the JVM,
`go test -cover`, cargo-llvm-cov for Rust. Prefer a tool that writes Cobertura XML, which
`eval_record.py` reads.

## Mutation score

A mutation tester injects small bugs (mutants) into the code and reruns the tests. The
mutation score is the share of mutants the tests catch.

- **Cost.** Mutants × test-suite time. Narrow the test command to the tests that exercise
  the mutated file.
- **Use.** Run it on deterministic scripts whose correctness matters.
- **Reading the result.** A survivor is either a missing test or an equivalent mutant,
  which no test can catch. Read the survivors before adding tests.

**cosmic-ray** (**run**: 8.9.0, works on native Windows):

```toml
# cr.toml
[cosmic-ray]
module-path = "<skill>/scripts/x.py"
timeout = 60.0
excluded-modules = []
test-command = "python -m pytest -x -q tests/test_x.py"

[cosmic-ray.distributor]
name = "local"
```

```bash
cosmic-ray init cr.toml session.sqlite && cosmic-ray baseline cr.toml
cosmic-ray exec cr.toml session.sqlite
cr-report session.sqlite          # "surviving mutants: 86 (45.99%)" plus per-mutant outcomes
cr-rate session.sqlite            # survival rate in percent; mutation_score = 1 - rate/100
```

To see which lines the survivors are on, read the `mutation_specs` and `work_results`
tables in the session SQLite file, joined on `job_id`, where `test_outcome` is SURVIVED.

`cosmic-ray baseline` must pass first. If it fails, the test command itself is broken.

**mutmut** 3.8 (**run**) refuses to start on native Windows ("please use the WSL"). Use it on
Linux, macOS or WSL. *Examples* for other languages: Stryker (JS/TS, C#, Scala), PIT (Java),
cargo-mutants (Rust).

Record the result with `--metric mutation_score=<0..1>`.

## Skill-specific metrics

Generic metrics miss what makes a particular skill good. Propose one to three metrics that
fit the skill, saying how each is measured, and let the user choose:

| Skill type | Example metric | Measured by |
|---|---|---|
| Reviewer or linter (code, SQL, docs) | Precision and recall of findings on seeded issues | Seeded fixtures with a known answer key |
| Extractor or summarizer | Field-level accuracy; invented-fact count | Deterministic comparison with expected fields; judge for invented facts |
| Generator (code, config, docs) | Share of outputs that build, run and pass tests | Execution |
| Converter or normalizer | Exact-match rate against golden files | Diff |
| Interactive | Redundant-question rate; required facts collected | Simulated-user transcripts |
| Release notes or changelog | Share of commits in the right group; breaking changes listed first | Fixture repo with a known answer |

## Recording

Pass result files to `eval_record.py`. It reads coverage.py JSON, Cobertura XML and
`req_trace.py` reports, plus Waza, `claude plugin eval` and `benchmark.json` results.

```bash
python scripts/eval_record.py --skill <skill-dir> --condition current \
  --results evals/runs/waza.json --results evals/runs/coverage.xml --results evals/results/req-trace.json \
  --metric mutation_score=0.86 --mlflow
```

With `--mlflow`, every metric lands in the same MLflow run: `code_coverage`,
`branch_coverage`, `requirement_coverage`, `mutation_score`, pass rates. Each is comparable
across runs in the MLflow UI.

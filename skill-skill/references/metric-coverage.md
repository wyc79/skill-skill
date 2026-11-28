# Code coverage

Code coverage measures which lines and branches the tests run: the tests of bundled
scripts, or of code the skill generates when the user wants that. It shows what the tests
never run. It does not show that the tested code is correct.

**Input:** the scripts and their tests. **Output:** a coverage.py JSON report or a
Cobertura XML file for `eval_record.py`.

Tools are marked **run** (executed on Windows 11 with Python 3.13, November 2026) or
*example* (a well-known tool, not checked here, so confirm its docs first).

## Python (**run**: coverage 7.17.5, pytest-cov 7.1.0, installed in a venv)

```bash
python -m venv .venv && .venv/bin/pip install pytest pytest-cov    # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest tests/ --cov=<skill>/scripts --cov-branch \
  --cov-report=term --cov-report=json:evals/runs/coverage.json --cov-report=xml:evals/runs/coverage.xml
```

**Report line and branch coverage separately.** With `--cov-branch`, coverage.py's
headline figure combines lines and branches; so does `totals.percent_covered` in its JSON.

| Measure | Where to read it |
|---|---|
| Line coverage | `totals.percent_statements_covered` in the JSON; `line-rate` in Cobertura XML |
| Branch coverage | `branch-rate` in Cobertura XML |

`eval_record.py` records `code_coverage` (lines), `branch_coverage` and
`combined_coverage`.

## Pitfall: code started as a subprocess (**run**)

Coverage does not measure code that the tests start as a subprocess
(`subprocess.run([sys.executable, "scripts/x.py"])`) by default. In one run it showed 0% for
a script whose tests all passed. Fix it with a coverage config, then pass
`--cov --cov-config=<file>`:

```ini
[run]
branch = True
patch = subprocess
source = <skill>/scripts
```

The data file `.coverage` lands in the working directory, so gitignore it.

## Other languages (*examples*)

- c8 or nyc for JavaScript;
- JaCoCo for the JVM;
- `go test -cover`;
- cargo-llvm-cov for Rust.

Prefer a tool that writes Cobertura XML, which `eval_record.py` reads.

# Requirement coverage

Requirement coverage is the share of in-scope requirements that at least one eval case or
unit test checks.

**Input:**
- requirements with IDs, from Step 2;
- `evals/evals.json`;
- the unit tests.

**Output:** `evals/results/req-trace.json`.

Tools are marked **run** (executed on Windows 11 with Python 3.13, November 2026).

## Link

- **Eval cases.** Each case lists the requirements it checks:
  `"requirements": ["REQ-3", "REQ-4"]`.
- **Unit tests.** A test counts when its name or docstring names the ID.
- **Out of scope.** Items under an "Out of scope" heading in the requirements file are
  counted separately.

## Measure (**run**)

```bash
python scripts/req_trace.py --requirements evals/requirements.md --evals evals/evals.json \
  --tests "tests/*.py" --out evals/results/req-trace.json
```

The report gives:

- `requirement_coverage`: in-scope requirements linked to at least one case or test;
- `uncovered`: the IDs with no test;
- `out_of_scope`;
- `unknown_ids`: IDs that are referenced but never defined;
- `cases_without_requirements`.

With `--case-results results.json` (`{"case-id": true|false}`), it also reports
`requirement_coverage_verified` (every linked case passed) and `failing`.

## Trigger coverage with Waza (**run**, offline)

`waza spec verify <skill-dir> <eval.yaml> [--fail]` checks whether the eval tasks exercise
the description's "USE FOR" and "DO NOT USE FOR" triggers. It covers only the skill's own
triggers, not an external requirements document.

# Mutation score

A mutation tester injects small bugs (mutants) into the code and reruns the tests. The
mutation score is the share of mutants the tests catch.

**Input:** a script and the tests that exercise it. **Output:** `mutation_score`, a number
from 0 to 1, recorded with `eval_record.py --metric mutation_score=<value>`.

Tools are marked **run** (executed on Windows 11 with Python 3.13, November 2026) or
*example* (a well-known tool, not checked here, so confirm its docs first).

- **Cost.** Mutants × test-suite time. Narrow the test command to the tests that exercise
  the mutated file.
- **Use.** Run it on deterministic scripts whose correctness matters.
- **Reading the result.** A survivor is either a missing test or an equivalent mutant,
  which no test can catch. Read the survivors before adding tests.

## cosmic-ray (**run**: 8.9.0, works on native Windows)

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

- **Baseline first.** `cosmic-ray baseline` must pass. If it fails, the test command itself
  is broken.
- **Finding survivors.** To see which lines the survivors are on, join the
  `mutation_specs` and `work_results` tables in the session SQLite file on `job_id`, and
  keep rows whose `test_outcome` is SURVIVED.
- **Git.** Gitignore `session.sqlite`.

## Other tools

- **mutmut 3.8** (**run**) refuses to start on native Windows ("please use the WSL"). Use
  it on Linux, macOS or WSL.
- *Examples* for other languages:
  - Stryker (JavaScript and TypeScript, C#, Scala);
  - PIT (Java);
  - cargo-mutants (Rust).

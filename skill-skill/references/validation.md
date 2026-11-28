# Validating a skill folder

These are static checks of the skill folder against the Agent Skills specification. They
need no agent runs. Facts are marked **run** (executed on Windows 11, November 2026).

## skills-ref, the reference validator (**run**)

- **Install** in a venv:
  `python -m venv .venv && .venv/bin/pip install "git+https://github.com/agentskills/agentskills#subdirectory=skills-ref"`.
  On Windows, pip is at `.venv\Scripts\pip`.
- **Validate** with `skills-ref validate <skill-dir>`. Exit code 0 means the folder is valid.
- **Windows with a non-UTF-8 locale.** Set `PYTHONUTF8=1`. Otherwise it crashes on
  non-ASCII text.
- **Wrong package.** Don't use the PyPI package `skills-ref` 0.1.1. It is older, and it
  installs a binary called `agentskills`.

## waza check \<skill-dir\> (**run**)

It checks spec compliance, the token budget, and whether evals exist.

- **Not a CI gate.** It exits 0 even for a skill it reports as failing the spec, so read its
  output. `waza tokens check --strict` can gate in CI.
- **Token budget.** Its default budget for SKILL.md (500 tokens) is far below the spec's
  recommendation of 5k, so treat that warning as advisory.
- **`compatibility` field.** It reports a string `compatibility` field as "must be a map".
  The spec defines `compatibility` as a string of at most 500 characters, and skills-ref
  accepts one, so follow the spec.
- **Installing Waza.** See [backend-waza.md](backend-waza.md).

## Python on Windows (**run**)

`python` may be the Microsoft Store alias, which prints "Python was not found". Find a real
interpreter before relying on scripts or code graders.

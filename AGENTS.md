# AGENTS.md

skill-skill is an Agent Skill that builds, evaluates and maintains Agent Skills test-first.
The skill is in `skill-skill/`. Its self-evaluation (cases, harness and results) is in `evals/`.

## Check

- `sh tools/check.sh` validates `skill-skill/` with skills-ref and runs `evals/test_scripts.py`.
  It must be green before every commit; the pre-commit hook and CI run it too.
- Set-up once per clone: `git config core.hooksPath .githooks`, then
  `python -m venv .venv && .venv/bin/pip install -r evals/grader-requirements.txt`
  (on Windows, `.venv\Scripts\pip`).

## Workflow

- **Editing the skill, its front matter included:** use `skill-skill` and follow its own
  `references/release.md`. Run the check after the edit: reading the file does not validate it.
- **Evaluation runs:** see `evals/README.md`. Raw runs go to `evals/runs/`, which is gitignored.

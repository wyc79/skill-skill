#!/bin/sh
# The check: validate the skill folder, then run the tests of its scripts and of the harness.
# Green before every commit; the pre-commit hook and CI run it too.
set -e
cd "$(dirname "$0")/.."
export PYTHONUTF8=1
bin=.venv/bin; [ -d .venv/Scripts ] && bin=.venv/Scripts
[ -d "$bin" ] && PATH="$PWD/$bin:$PATH"
command -v skills-ref >/dev/null || { echo "check: skills-ref not found; see Set-up in AGENTS.md" >&2; exit 1; }
for f in */SKILL.md; do skills-ref validate "${f%/SKILL.md}"; done
python -m pytest -q evals/test_scripts.py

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

## The repository check (**run**: hook and red proof, Windows 11, December 2026; CI not run)

A skill loads only when its description matches the request, and for a one-line edit it
often does not. The repository therefore runs the validation, whichever agent or person
commits. Its files:

| File | Holds |
|---|---|
| `tools/check.sh` | The one check, below |
| `.githooks/pre-commit` | `#!/bin/sh` and `exec sh tools/check.sh` |
| `.github/workflows/check.yml` | The same check in CI, below. On another forge, its own CI file. |
| `AGENTS.md` | What the repository is, the check, the once-per-clone set-up and the workflow line, below |
| `CLAUDE.md` | The single line `@AGENTS.md`. Headless `claude -p` did not read `AGENTS.md` without it (measured in another skill's evaluation, Claude Code 2.1.241). A markdown link imports nothing. |
| `.gitattributes` | `*.sh text eol=lf` and `.githooks/* text eol=lf`. A CRLF checkout breaks `sh`. |

```sh
#!/bin/sh
# The check: validate every skill folder, then run the scripts' tests. Green before every commit.
set -e
cd "$(dirname "$0")/.."
export PYTHONUTF8=1
bin=.venv/bin; [ -d .venv/Scripts ] && bin=.venv/Scripts
[ -d "$bin" ] && PATH="$PWD/$bin:$PATH"
command -v skills-ref >/dev/null || { echo "check: skills-ref not found; see Set-up in AGENTS.md" >&2; exit 1; }
for f in */SKILL.md; do skills-ref validate "${f%/SKILL.md}"; done
if [ -d tests ]; then python -m pytest -q tests; fi
```

```yaml
name: check
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install pytest "git+https://github.com/agentskills/agentskills#subdirectory=skills-ref"
      - run: sh tools/check.sh
```

```markdown
## Check

- `sh tools/check.sh` validates every skill folder and runs `tests/`. It must be green before
  every commit; the pre-commit hook and CI run it too.
- Set-up once per clone: `git config core.hooksPath .githooks`, and skills-ref in `.venv`.

## Workflow

- **Editing a skill, its front matter included:** `skill-skill`. Without it, run the check
  after the edit: reading the file does not validate it.
```

- **Turn the hook on** in this clone with `git config core.hooksPath .githooks`, a local
  setting. Commit both scripts executable: `git update-index --chmod=+x tools/check.sh
  .githooks/pre-commit`.
- **Red proof.** Add an unquoted `: ` to the description and run `sh .githooks/pre-commit`. It
  must exit non-zero with the YAML error. Restore the line, and it is green again.
- **A repository that already has a hook manager or CI** (pre-commit, husky, lefthook) runs
  the same check from it instead.

## Python on Windows (**run**)

`python` may be the Microsoft Store alias, which prints "Python was not found". Find a real
interpreter before relying on scripts or code graders.

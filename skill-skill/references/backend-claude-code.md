# Runner: Claude Code

How to run with/without-skill evaluations when the agent under test is Claude Code. Facts
are marked **run** (executed on Windows 11 with Claude Code 2.1.331–2.1.332, November
2026, or, where stated, on macOS with 2.1.241, December 2026) or **source** (from `--help`
or docs, not run here). If the version has moved on, check `--help`.

| Recipe | Use when |
|---|---|
| `claude plugin eval` | macOS or Linux, or cases that need no shell tools |
| `claude -p` in isolated workspaces | Any OS, including cases that need shell tools on Windows |

## `claude plugin eval`

There is no public documentation page yet. These facts come from `--help` and runs here.

- **Case layout.** Each case is `evals/<case>/prompt.md` plus `evals/<case>/graders/*.md`.
- **prompt.md frontmatter.** It accepts `plugins`, `runs`, `max_turns`, `timeout_seconds`,
  `allowed_tools`, `disallowed_tools`, `model`, `append_system_prompt` and `tags`. The body
  is the prompt.
- **Grader types:**
  - `regex` (`pattern`, `match`, `target`);
  - `tool_used` (`tool`, `input_match`, `min`, `max`);
  - `tool_order`;
  - `file_exists` (`path`);
  - `llm` (`criteria`, decided by a majority of 3 votes);
  - `baseline`.

  Inputs come from `target`: `last_message`, `trace`, `files`, or
  `{source: file, path: …}`.
- **Fixtures.** Add a `case.yaml` with `schema_version: "1.1"` and
  `context.scaffold_script: setup.sh`, then run with `--scaffold`.
- **Evals at the repository root** (**run**). Point each case at the skill folder, relative
  to the case folder:

```markdown
---
plugins: ["../../my-skill"]
runs: 3
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill, Write]
---
Scale this recipe from 4 to 6 servings: ...
```

```markdown
---
type: llm
---
Every quantity is multiplied by 1.5 and keeps its unit.
```

- **Running** (**run**). From the repository root:
  `claude plugin eval . --ablation with-without --runs 3 --model <model> --no-publish --trust-plugin --json evals/runs/plugin-eval.json`.
  - Without `plugins:`, the repository root resolves no plugin, and the eval silently runs
    a single arm.
  - A bare skill folder (one containing `SKILL.md`) also works as a target, but then
    `evals/` must sit inside the skill folder.
  - Optional flags: `--allow-tools Write Edit Bash`, `--max-cost-usd 5`, `-j 4`.
  - Claude Code 2.1.241 rejects `--trust-plugin` (**run**: macOS). Where
    `claude plugin eval --help` does not list it, use the `claude -p` recipe below.
- **Isolation.** Each run gets a fresh HOME and config directory. Only the plugin under test
  is loaded, and the baseline arm loads none.
- **Output** (**run**). The JSON holds `costUsd`;
  `cases[].arms.{with,without}[] {score, passed, costUsd, turns, durationSeconds, graders[]}`;
  `cases[].aggregates {passRate, passRateWithout, delta}`; and
  `aggregates {overallPassRate, meanDelta}`. `scripts/eval_record.py` reads this format.
- **Trigger graders.** Under `with-without`, a `tool_used: Skill` grader becomes an
  unscored indicator. For trigger evals, use `--ablation none` with:
  - positives: `min: 1`;
  - negatives: `min: 0, max: 0`;
  - `input_match: '"skill"\s*:\s*"(?:[\w-]+:)?my-skill"'`.
- **Native Windows** (**run**):
  - Any case that grants Bash or PowerShell fails with "A shell tool … was granted but this
    machine cannot confine it".
  - A PATH entry the process cannot read, such as
    `C:\WINDOWS\system32\config\systemprofile\AppData\Local\Microsoft\WindowsApps`, fails
    earlier, with EPERM.
  - Workarounds: run from WSL, limit the cases to file tools, or use the `claude -p` recipe
    below.

## `claude -p` in isolated workspaces

This works on any OS (**run**). Use it when shell tools are needed on Windows, or when you
want full control.

```bash
ws=$(mktemp -d)                                     # outside the skill's repository
cp -r fixtures/case-1/. "$ws"/                      # same starting state for both arms
mkdir -p "$ws/.claude/skills" && cp -r my-skill "$ws/.claude/skills/"   # with-skill arm only
cd "$ws" && env -u CLAUDECODE claude -p --setting-sources project --model <model> \
  --permission-mode auto --no-session-persistence --max-budget-usd 2 \
  --output-format stream-json --verbose -- "<prompt>" > trace.jsonl
```

- **Isolation.** `--setting-sources project` skips user-level skills, plugins, hooks and
  settings. The session then sees only `<ws>/.claude/skills/` and Claude Code's built-in
  skills (**run**). Tools on PATH stay available to every arm. Use identical flags for
  both arms.
  - `--safe-mode` also hides project skills, so it cannot serve the with-skill arm.
- **Launching from inside a Claude Code session.** Drop the parent's `CLAUDE*` environment
  variables, because they tie the child run to the parent session.
- **Prompt position.** Put the prompt after `--`. Otherwise variadic flags such as
  `--disallowedTools` swallow it (**run**).
- **Reading the trace.**
  - Each `"type": "result"` line closes one turn of the session. Background subagents and
    scheduled wakeups add more of them (**run**: 2.1.335): the report can be in an earlier
    one, and the last can be empty or a short follow-up. Take every non-empty `result` as
    the report, and add up `num_turns`. `total_cost_usd` (subagents included, **run**:
    2.1.332) and `modelUsage`, the tokens per model, are cumulative: read them from the last.
  - A `tool_use` block named `Skill`, whose `input.skill` names your skill, shows that the
    skill activated.
  - The first line (`"subtype": "init"`) has `claude_code_version`, the version that
    actually ran.
  - Thinking blocks are empty (**run**: macOS, 2.1.241), so a trace cannot show whether a
    section of the skill mattered. To find out, remove the section and re-run the cases
    that reach it.
- **Timing.** Measure wall-clock time yourself. The result's `duration_ms` leaves out time
  spent waiting on background subagents. In one run it reported 90 s for 285 s of wall time
  (**run**).
- **Trigger evals.** Give each run a fresh workspace with the skill installed, and count
  the runs whose `Skill` calls include the skill. running.md sets the number of runs.
  - **Other skills.** `--setting-sources project` hides the user's skills, and
    `claude plugin eval` loads only the plugin under test. To run among other skills, copy
    them into `<ws>/.claude/skills/` too.
  - **Fixtures.** Copy a query's fixture in and commit it before the run
    (`git init -q && git add -A && git commit -qm fixture`).
  - Pass threshold (agentskills.io convention): a trigger rate of at least 0.5 for
    positives, and below 0.5 for negatives.
  - **Tools.** Pass `--tools Skill,Read,Glob,Grep` (plugin eval: `allowed_tools`). The
    agent can still read the fixture and choose a skill, but it cannot carry out the
    request. Without this, a negative query runs on your machine: "Install the pdf skill"
    loaded a neighbouring skill, which called `npx skills add … -g -y` (**run**: Windows,
    2.1.335). `--max-budget-usd 0.5` caps the rest.
  - **Reading a miss.** Read it by the result's `subtype`:
    - `error_max_budget_usd`: the budget stopped the run. Re-run it with a larger budget
      before counting it.
    - `success` with no `Skill` call: the agent chose to do the task itself.

    In one evaluation every miss was of the second kind, and a $0.30 cap stopped none of
    them. When the skill fired, it did so within the first two tool calls (**run**: macOS,
    2.1.241).

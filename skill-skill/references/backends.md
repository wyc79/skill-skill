# Evaluation backends

Verified recipes for running with/without-skill evaluations. Each section says how the
facts were checked: **run** means executed (Windows 11, Claude Code 2.1.331, Waza 0.42.0,
November 2026); **source** means read in the tool's source or docs, but not run here.
Check the tool's `--help` if a version has moved on.

## Contents

- Detect what is available
- Waza (GitHub Copilot runtime)
- Claude Code: `claude plugin eval`
- Claude Code: `claude -p` in isolated workspaces
- Promptfoo (Claude Agent SDK, Codex SDK, OpenCode)
- Anthropic skill-creator
- Subagents (any runtime)
- Static validation: skills-ref and waza check

## Detect what is available

```bash
waza --version; claude --version; promptfoo --version; codex --version
python -c "import mlflow, scipy; print(mlflow.__version__, scipy.__version__)"
```

On Windows, `python` may be the Microsoft Store alias, which prints "Python was not found"
(**run**). Find a real interpreter before relying on scripts or code graders.

## Waza (GitHub Copilot runtime)

Source: <https://github.com/microsoft/waza>. A Go CLI, MIT licensed.

- **Install.** Ask first, because each option installs into the user's profile:
  - Linux or macOS: `curl -fsSL https://raw.githubusercontent.com/microsoft/waza/main/install.sh | bash`
  - Windows: `irm https://raw.githubusercontent.com/microsoft/waza/main/install.ps1 | iex`, which installs to `%LOCALAPPDATA%\Microsoft\Waza`.
  - No install: `gh release download v0.42.0 -R microsoft/waza -p 'waza-windows-amd64.exe'` into a scratch directory (**run**).
  - `go install` is not supported.
  - Set `WAZA_TELEMETRY_OPTOUT=1` to turn off telemetry.
- **Executors.** Only `copilot-sdk` and `mock` exist (**source**).
  - `mock` exercises the harness only; it never runs the skill.
  - Real runs, LLM graders and trigger tests need `copilot login`, `GITHUB_TOKEN` in CI, or bring-your-own-key variables (`COPILOT_PROVIDER`, `COPILOT_BASE_URL`, `COPILOT_API_KEY`).
  - Waza has **no Claude Code or Codex engine**. The agent it measures is the Copilot harness.
  - A `copilot-sdk` run unpacks a Copilot runtime of about 350 MB into the user profile, at `%LOCALAPPDATA%\copilot-sdk\<version>\` on Windows. This happens even when the `waza` binary is project-local (**run**: Waza 0.42.0, runtime 1.0.112). That counts as a user-level install, so ask first.
- **Layout.**
  - Files: `eval.yaml`, `tasks/*.yaml` and `fixtures/`.
  - Waza looks for `<skill>/evals/eval.yaml`, `<skill>/eval.yaml`, or `<root>/evals/<skill-name>/eval.yaml` (**source**). Use the last one so evals stay out of the installable folder.
  - `waza run <path>/eval.yaml` also takes an explicit path (**run**).

```yaml
# evals/<skill-name>/eval.yaml
name: my-skill-eval
skill: my-skill
config: {trials_per_task: 3, executor: copilot-sdk, model: <model-id>}
tasks: ["tasks/*.yaml"]
```

```yaml
# evals/<skill-name>/tasks/basic.yaml
id: basic-001
inputs: {prompt: "Explain this code to me", files: [{path: factorial.py}]}
expected: {output_contains: ["recursive"]}
graders:
  - {name: mentions_base_case, type: text, config: {regex_match: ["base case"]}}
```

- **Graders** (**source**): `code`, `prompt`, `text`, `file`, `json_schema`, `program`, `behavior`, `action_sequence`, `skill_invocation`, `trigger`, `diff`, `tool_constraint`, `tool_calls`.
  - `code` graders need `python` or `node` on PATH. With the Store alias they fail with exit 9009 (**run**).
- **Baseline.** `waza run evals/<skill>/eval.yaml --baseline --trials 3 -o evals/runs/waza.json` runs every task twice, with skills disabled and enabled. Each task gets `skill_impact {pass_rate_with_skills, pass_rate_baseline, delta}`.
- **Triggers.** Put `trigger_tests.yaml` (`should_trigger_prompts` / `should_not_trigger_prompts`) next to `eval.yaml`.
  - Set `config.inject_skill_body: false` so routing is actually tested.
  - Results land in `trigger_metrics {precision, recall, f1, accuracy}`.
  - The `trigger` grader type is a keyword heuristic, not a model run.
- **Multi-turn.** Use `inputs.follow_up_prompts`, or `inputs.responder {instructions, max_followups}` for an LLM-simulated user. Grade turns with `checkpoints`.
- **Results** (**run**, schema 1.9). JSON is written only with `-o file.json` or `--output-dir`.
  - Top-level fields: `summary.success_rate`, `aggregate_score`, `duration_ms`, `statistics.bootstrap_ci`, `success_rate_ci`, `tasks[].stats.pass_rate`, `trigger_metrics`.
  - `scripts/eval_record.py` reads this format.
- **Compare.** `waza compare a.json b.json` compares two result files. `waza gate --baseline b.json --current c.json` exits 1 on a regression.
- **Limits.** No seed or temperature control. No MLflow integration (**source**).

## Claude Code: `claude plugin eval`

There is no public documentation page yet. These facts come from `--help` and runs here.

- **Case layout.** Each case is `evals/<case>/prompt.md` plus `evals/<case>/graders/*.md`.
- **prompt.md frontmatter:** `plugins`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`, `disallowed_tools`, `model`, `append_system_prompt`, `tags`. The body is the prompt.
- **Grader types:** `regex` (`pattern`, `match`, `target`), `tool_used` (`tool`, `input_match`, `min`, `max`), `tool_order`, `file_exists` (`path`), `llm` (`criteria`, judged by majority of 3 votes), `baseline`.
  - Inputs come from `target`: `last_message`, `trace`, `files`, or `{source: file, path: …}`.
- **Fixtures.** Add a `case.yaml` with `schema_version: "1.1"` and `context.scaffold_script: setup.sh`, then run with `--scaffold`.
- **Keeping evals at the repo root** (**run**). Point each case at the skill folder, relative to the case folder:

```markdown
---
plugins: ["../../my-skill"]
runs: 3
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill, Write]
---
Summarize this support thread: ...
```

```markdown
---
type: llm
---
The summary names the customer, the product and an urgency level with a reason.
```

- **Run** from the repo root (**run**):
  `claude plugin eval . --ablation with-without --runs 3 --model <model> --no-publish --trust-plugin --json evals/runs/plugin-eval.json`.
  - Without `plugins:`, the repo root resolves no plugin and silently runs a single arm.
  - A bare skill folder (containing `SKILL.md`) also works as a target, but then `evals/` must sit inside the skill folder.
  - Optional flags: `--allow-tools Write Edit Bash`, `--max-cost-usd 5`, `-j 4`.
- **Isolation.** Each run gets a fresh HOME and config directory. Only the plugin under test is loaded, and the baseline arm loads none.
- **Output** (**run**): `costUsd`, `cases[].arms.{with,without}[] {score, passed, costUsd, turns, durationSeconds, graders[]}`, `cases[].aggregates {passRate, passRateWithout, delta}`, `aggregates {overallPassRate, meanDelta}`. `scripts/eval_record.py` reads this format.
- **Trigger graders.** Under `with-without`, a `tool_used: Skill` grader becomes an unscored indicator. For trigger evals use `--ablation none` with:
  - positives: `min: 1`
  - negatives: `min: 0, max: 0`
  - `input_match: '"skill"\s*:\s*"(?:[\w-]+:)?my-skill"'`
- **Native Windows** (**run**):
  - Any case that grants Bash or PowerShell fails with "A shell tool … was granted but this machine cannot confine it".
  - A PATH entry the process cannot read (for example `C:\WINDOWS\system32\config\systemprofile\AppData\Local\Microsoft\WindowsApps`) fails earlier, with EPERM.
  - Workarounds: run from WSL, limit cases to file tools, or use the `claude -p` recipe below.

## Claude Code: `claude -p` in isolated workspaces

Works on any OS (**run**). Use it when shell tools are needed on Windows, or when you
want full control.

```bash
ws=$(mktemp -d)                                     # outside the skill's repository
cp -r fixtures/case-1/. "$ws"/                      # same starting state for both arms
mkdir -p "$ws/.claude/skills" && cp -r my-skill "$ws/.claude/skills/"   # with-skill arm only
cd "$ws" && env -u CLAUDECODE claude -p --setting-sources project --model <model> \
  --permission-mode auto --no-session-persistence --max-budget-usd 2 \
  --output-format stream-json --verbose -- "<prompt>" > trace.jsonl
```

- **Isolation.** `--setting-sources project` skips user-level skills, plugins, hooks and settings. The session then sees only `<ws>/.claude/skills/` and Claude Code's built-in skills (**run**). Use identical flags for both arms.
  - `--safe-mode` also hides project skills, so it can't serve the with-skill arm.
- **Launching from inside a Claude Code session.** Drop the parent's `CLAUDE*` environment variables, because they tie the child run to the parent session.
- **Prompt position.** Put the prompt after `--`. Variadic flags such as `--disallowedTools` otherwise swallow it (**run**).
- **Reading the trace.** The last stream-json line (`"type": "result"`) has `total_cost_usd` (subagents included), `num_turns` and `modelUsage` (tokens per model). A `tool_use` block named `Skill` with `input.skill` naming your skill shows that it activated.
- **Timing.** Measure wall-clock time yourself. The result's `duration_ms` leaves out time spent waiting on background subagents; in one run it reported 90 s for 285 s of wall time (**run**).
- **Trigger evals.** Run each query 3 times with the skill installed, and count runs whose `Skill` calls include the skill. The pass threshold is a trigger rate ≥ 0.5 for positives and < 0.5 for negatives (agentskills.io convention).
  - `--max-budget-usd 0.5` keeps positives from doing the whole task.

## Promptfoo (Claude Agent SDK, Codex SDK, OpenCode)

Source: <https://www.promptfoo.dev/docs/guides/test-agent-skills/> (**source**, not run here).

- **Install** locally: `npm install promptfoo @anthropic-ai/claude-agent-sdk`.
- **Providers:**
  - `anthropic:claude-agent-sdk` with `config.working_dir` and `setting_sources: ['project']`, so `.claude/skills/` is discovered. The default is no discovery.
  - Codex: `openai:codex-sdk`, which loads `.agents/skills/` from `working_dir`. Set `cli_env.CODEX_HOME` to isolate it from personal config.
- **Baseline.** Use two providers whose `working_dir` fixtures differ only by the skill folder. The docs compare v1 against v2; a no-skill provider works the same way.
- **Assertions.** `skill-used` and `not-skill-used` give trigger checks. With `tracing.enabled` you also get `trajectory:tool-used` and `trajectory:tool-sequence`.
- **Run.** `npx promptfoo eval -c promptfooconfig.yaml --repeat 3 --no-cache -o evals/runs/promptfoo.json`. `eval_record.py` does not parse this format, so pass metrics with `--metric`.

## Anthropic skill-creator

Source: <https://github.com/anthropics/skills/tree/main/skills/skill-creator> (**source**).

- **Runs.** Subagent-driven, using the workspace layout `<skill>-workspace/iteration-N/eval-<id>/{with_skill,without_skill}/run-N/{outputs/, timing.json, grading.json}`.
- **Aggregation.** `python -m scripts.aggregate_benchmark <ws>/iteration-N --skill-name <name>` writes `benchmark.json`. It finds runs only in `run-N` folders, and it hard-codes the runs count and model name, so correct those after running it.
- **Viewer.** `eval-viewer/generate_review.py <ws>` gives a human review page.
- **Description optimization.** `scripts.run_loop` drives `claude -p`. On native Windows its `run_eval.py` reports every query as "not triggered" because `select()` fails on pipes. Run it under WSL, macOS or Linux, or use the trigger recipes above.

## Subagents (any runtime)

Cheapest option, weakest isolation.

- **Spawning.** For each case, spawn two fresh subagents in the same turn:
  - with: "Read `<abs>/SKILL.md` and follow it. Task: `<prompt>`. Work only in `<ws>/eval-<id>/with_skill/outputs/`."
  - without: "Task: `<prompt>`. Work only in `<ws>/eval-<id>/without_skill/outputs/`. Do not open `<skill path>`."
- **Timing.** Save tokens and duration from each subagent's completion notice to `timing.json` beside its outputs.
- **Limits.** The with-skill arm is force-fed the skill, so it measures instruction-following, not triggering. Test triggering separately. Subagents may also see the parent's installed skills; say so in the report.

## Static validation: skills-ref and waza check

- **skills-ref**, the Agent Skills reference validator (**run**):
  - Install in a venv: `python -m venv .venv && .venv/bin/pip install "git+https://github.com/agentskills/agentskills#subdirectory=skills-ref"`. On Windows the pip path is `.venv\Scripts\pip`.
  - Validate: `skills-ref validate <skill-dir>`. Exit 0 means valid.
  - On Windows with a non-UTF-8 locale, set `PYTHONUTF8=1`, or it crashes on non-ASCII text.
  - Don't use the PyPI package `skills-ref` 0.1.1: it is older and installs a binary called `agentskills`.
- **waza check \<skill-dir\>** checks spec compliance, token budget and whether evals exist (**run**).
  - It exits 0 even for a skill it reports as failing the spec, so read its output; it can't serve as a CI gate.
  - `waza tokens check --strict` can gate in CI.
  - Its default SKILL.md token budget (500) is far below the spec's 5k recommendation, so treat that warning as advisory.
  - It reports a string `compatibility` field as "must be a map". The spec defines `compatibility` as a string of at most 500 characters, and skills-ref accepts one, so follow the spec.

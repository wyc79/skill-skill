# Runner: Waza (GitHub Copilot runtime)

Waza runs with/without-skill evaluations of the **GitHub Copilot** agent. It has no Claude
Code or Codex engine, so for those runtimes use another runner. Facts are marked **run**
(executed on Windows 11 with Waza 0.42.0, November 2026) or **source** (from the source code
or docs, not run here).

Source: <https://github.com/microsoft/waza>. Waza is a Go CLI under the MIT license.

## Install

Ask first: each option below installs into the user's profile.

- **Linux or macOS:**
  `curl -fsSL https://raw.githubusercontent.com/microsoft/waza/main/install.sh | bash`.
- **Windows:**
  `irm https://raw.githubusercontent.com/microsoft/waza/main/install.ps1 | iex`, which
  installs to `%LOCALAPPDATA%\Microsoft\Waza`.
- **No install** (**run**):
  `gh release download v0.42.0 -R microsoft/waza -p 'waza-windows-amd64.exe'` into a scratch
  directory.
- `go install` is not supported.
- Set `WAZA_TELEMETRY_OPTOUT=1` to turn telemetry off.

## Executors (**source**)

Only `copilot-sdk` and `mock` exist.

- **mock.** It exercises the harness only. It never runs the skill.
- **Copilot sign-in.** Real runs, LLM graders and trigger tests need one of:
  - `copilot login`;
  - `GITHUB_TOKEN`, in CI;
  - bring-your-own-key variables: `COPILOT_PROVIDER`, `COPILOT_BASE_URL`,
    `COPILOT_API_KEY`.
- **The measured agent.** It is the Copilot harness.
- **Disk use** (**run**: Waza 0.42.0, runtime 1.0.112). A `copilot-sdk` run unpacks a
  Copilot runtime of about 350 MB into the user profile: on Windows, at
  `%LOCALAPPDATA%\copilot-sdk\<version>\`. This happens even when the `waza` binary is
  project-local. It counts as a user-level install, so ask first.

## Layout

- **Files.** `eval.yaml`, `tasks/*.yaml` and `fixtures/`.
- **Where Waza looks** (**source**): `<skill>/evals/eval.yaml`, `<skill>/eval.yaml`, or
  `<root>/evals/<skill-name>/eval.yaml`. Use the last one, so the evals stay out of the
  installable folder.
- **Explicit path** (**run**). `waza run <path>/eval.yaml` also works.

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

## Running

- **Graders** (**source**): `code`, `prompt`, `text`, `file`, `json_schema`, `program`,
  `behavior`, `action_sequence`, `skill_invocation`, `trigger`, `diff`,
  `tool_constraint` and `tool_calls`.
  - `code` graders need `python` or `node` on PATH. With the Microsoft Store alias they
    fail with exit code 9009 (**run**).
- **Baseline.** `waza run evals/<skill>/eval.yaml --baseline --trials 3 -o evals/runs/waza.json`
  runs every task twice, with skills disabled and enabled. Each task gets
  `skill_impact {pass_rate_with_skills, pass_rate_baseline, delta}`.
- **Triggers.** Put `trigger_tests.yaml` (`should_trigger_prompts`,
  `should_not_trigger_prompts`) next to `eval.yaml`.
  - Set `config.inject_skill_body: false`, so routing is actually tested.
  - Results land in `trigger_metrics {precision, recall, f1, accuracy}`.
  - The `trigger` grader type is a keyword heuristic, not a model run.
- **Multi-turn.** Use `inputs.follow_up_prompts`, or `inputs.responder {instructions,
  max_followups}` for an LLM-simulated user. Grade the turns with `checkpoints`.
- **Results** (**run**, schema 1.9). JSON is written only with `-o file.json` or
  `--output-dir`.
  - Top-level fields: `summary.success_rate`, `aggregate_score`, `duration_ms`,
    `statistics.bootstrap_ci`, `success_rate_ci`, `tasks[].stats.pass_rate` and
    `trigger_metrics`.
  - `scripts/eval_record.py` reads this format.
- **Compare.**
  - `waza compare a.json b.json` compares two result files.
  - `waza gate --baseline b.json --current c.json` exits 1 on a regression.
- **Limits.** No seed or temperature control, and no MLflow integration (**source**).

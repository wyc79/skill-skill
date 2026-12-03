# Runner: subagents (any runtime), and skill-creator's tools

Subagents work in any runtime that can spawn them. This is the cheapest runner, and the
one with the weakest isolation. skill-creator's aggregation and review tools read the
same run layout.

## Subagent runs

- **Spawning.** For each case, spawn a fresh subagent per arm, all in the same turn. Spawn
  only the arms the request needs (SKILL.md, *How much of this to use*).
  - with the skill: "Read `<abs>/SKILL.md` and follow it. Task: `<prompt>`. Work only in
    `<ws>/eval-<id>/with_skill/outputs/`."
  - without the skill: "Task: `<prompt>`. Work only in
    `<ws>/eval-<id>/without_skill/outputs/`. Do not open `<skill path>`."
- **Saving.** Each subagent writes its own outputs. Save the tokens and duration from its
  completion notice to `timing.json` beside those outputs.
- **Limits.**
  - The with-skill arm is handed the skill directly, so it measures instruction-following,
    not triggering. Test triggering separately.
  - Subagents may also see the parent's installed skills. Say so in the report.

## skill-creator

Source: <https://github.com/anthropics/skills/tree/main/skills/skill-creator> (**source**:
read in its code, not run here).

- **Run layout.** skill-creator is subagent-driven. Its runs use
  `<skill>-workspace/iteration-N/eval-<id>/{with_skill,without_skill}/run-N/{outputs/, timing.json, grading.json}`.
- **Aggregation.**
  `python -m scripts.aggregate_benchmark <ws>/iteration-N --skill-name <name>` writes
  `benchmark.json`.
  - It finds runs only in `run-N` folders.
  - It hard-codes the runs count and the model name, so correct those afterwards.
- **Viewer.** `eval-viewer/generate_review.py <ws>` builds a page for human review.
- **Description optimization.** `scripts.run_loop` drives `claude -p`. On native Windows its
  `run_eval.py` reports every query as "not triggered", because `select()` fails on pipes.
  Run it under WSL, macOS or Linux, or use the trigger recipe in
  [backend-claude-code.md](backend-claude-code.md).

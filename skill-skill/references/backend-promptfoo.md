# Runner: Promptfoo (Claude Agent SDK, Codex SDK, OpenCode)

Use Promptfoo to run with/without-skill evaluations of agents built on an SDK.

Source: <https://www.promptfoo.dev/docs/guides/test-agent-skills/>. Everything here comes
from the docs (**source**); none of it was run here.

## Install

Install locally: `npm install promptfoo @anthropic-ai/claude-agent-sdk`.

## Providers

- **Claude Agent SDK.** Use `anthropic:claude-agent-sdk` with `config.working_dir` and
  `setting_sources: ['project']`, so that `.claude/skills/` is discovered. By default
  nothing is discovered.
- **Codex.** `openai:codex-sdk` loads `.agents/skills/` from `working_dir`. Set
  `cli_env.CODEX_HOME` to isolate it from personal config.

## Baseline

Use two providers whose `working_dir` fixtures differ only by the skill folder. The docs
compare v1 with v2; a provider without the skill works the same way.

## Assertions

- `skill-used` and `not-skill-used` give trigger checks.
- With `tracing.enabled` you also get `trajectory:tool-used` and
  `trajectory:tool-sequence`.

## Running

```bash
npx promptfoo eval -c promptfooconfig.yaml --repeat 3 --no-cache -o evals/runs/promptfoo.json
```

`eval_record.py` does not parse this output format, so pass its metrics with `--metric`.

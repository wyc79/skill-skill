# skill-skill

**Build skills. Test skills. Improve skills.**

A lightweight skill for building better Agent Skills through evaluation-driven development,
reproducible testing, and experiment tracking.

skill-skill turns your coding agent into a careful skill engineer. Ask it to make, change or
review a skill and it works test-first:

1. It checks whether you need a skill at all.
2. It writes evaluation cases before the skill.
3. It measures the agent *without* the skill, so there is a baseline to beat.
4. It builds the skill in a shareable repository layout.
5. It compares the two under identical conditions, records the result with the commit it
   came from, and tells you whether the skill earned its place.

It does not ship a framework. It drives tools that already exist ([Waza](https://github.com/microsoft/waza),
`claude plugin eval`, [Promptfoo](https://www.promptfoo.dev), [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator),
[skills-ref](https://github.com/agentskills/agentskills), [MLflow](https://mlflow.org), SciPy, pytest). Where those
tools leave a gap, it adds two small scripts.

## Why

A skill is a prompt that ships to other people's agents. If you don't test it, you can't
answer the basic questions:

- Does it change anything the model wouldn't have done anyway?
- Did the last edit make it better, or just different?
- Does it fire when it should, and stay quiet when it shouldn't?
- Is the extra context worth what it costs?

Without evaluation, "improvements" are often regressions, or come from loosened test
criteria. Some skills stop being needed when the next model ships. skill-skill applies the
discipline of test-driven development to skills: a failing baseline first, then the
smallest skill that fixes it, then evidence.

## Install

```sh
npx skills add wyc79/skill-skill
```

That finds the skill in [`skill-skill/`](skill-skill/) and installs it for the agents it
detects. Add `-a claude-code` to pick the agent, `-g` for a user-wide install, or `--list`
to look first. Only `SKILL.md`, `references/` and `scripts/` are installed; this repo's
`evals/` stays behind.

To install by hand, copy that one folder into your agent's skills directory, e.g.
`~/.claude/skills/` for Claude Code or `.agents/skills/` for most other agents:

```sh
git clone https://github.com/wyc79/skill-skill
cp -r skill-skill/skill-skill ~/.claude/skills/
```

Start a new agent session afterwards so the skill is picked up.

## Use

Just ask:

> Make a skill that turns our support email threads into structured tickets.

> I changed the commit-message skill — is the new version actually better? Don't release it unless it is.

> Our skills were written for an older model. Which ones are still worth keeping?

The agent picks an evaluation depth and says why. Then it works through the lifecycle below
and ends with a report in this shape (the numbers are illustrative):

```text
Depth: Quick — small team skill, low risk
Verdict: release — C passes 4/4 cases, A passes 1/4; negative trigger stays quiet
Runner: subagents (Claude Code 2.1.331), model claude-sonnet-5-5, 1 run per case
| Case            | Split   | A no skill | C current | Checked by        |
| normal-thread   | dev     | FAIL       | PASS      | field regex       |
| missing-product | dev     | FAIL       | PASS      | rubric (judge)    |
| ...
Cost (A → C): 41k → 58k tokens, 38 s → 52 s, $n/a
Not verified: trigger rate with other skills installed
Recorded: evals/results/records.jsonl @ 3f2c1ab
```

## Lifecycle

| Step | What happens |
|---|---|
| 1. Discovery | Is a skill the right tool? Always-on rules belong in `AGENTS.md`/`CLAUDE.md` or linter config; things the model already does need no skill; existing skills get reused. |
| 2. Specification | Activation and non-activation conditions, inputs and outputs, constraints, measurable acceptance criteria. |
| 3. Evaluation design | Cases in `evals/evals.json` before any implementation: normal, edge, invalid input, constraints, negative triggers, multi-turn and multi-skill where relevant. Holdout split. |
| 4. Baseline | The same cases without the skill, isolated from the skill's files. |
| 5. Implementation | A minimal, spec-valid SKILL.md aimed at the failures the baseline showed. |
| 6. Ablation | A (no skill), B (previous version), C (current), compared like for like. |
| 7. Validation | Deterministic checks → execution → rubric judge → human, cheapest reliable first. Regressions are classified as skill, artifact, trigger or integration. |
| 8. Tracking | One JSONL record per run, with commit, environment and metrics. Optionally MLflow. |
| 9. Statistics | Tests matched to the data type, or descriptive statistics when the sample is small. |
| 10. Quality gate | Criteria fixed in advance, never weakened to pass. Total cost of quality, not just tokens. |
| 11. Release | README, evaluation summary. Nothing pushed or published without your go-ahead. |

## Evaluation depths

| Depth | For | Involves |
|---|---|---|
| Quick | simple, low-risk skills | 3–5 cases, 1 run each with and without the skill, local JSONL record |
| Standard | maintained or public skills | 8–15 versioned cases, holdout split, 3 runs, previous-version comparison, trigger evals, release gate |
| Research | high-risk or experimental skills | repeated trials, multiple models, independent validation set, statistics, MLflow |

The agent recommends one and you can override it. Simple skills stay simple.

## Tools (all optional)

| Tool | Used for |
|---|---|
| [Waza](https://github.com/microsoft/waza) | Evaluation backend for the GitHub Copilot runtime (`--baseline` with/without runs, trigger tests, `compare`, `gate`) |
| `claude plugin eval` | Claude Code's built-in eval runner, with a with/without ablation arm |
| `claude -p --setting-sources project` | Isolated Claude Code runs on any OS |
| [Promptfoo](https://www.promptfoo.dev/docs/guides/test-agent-skills/) | Claude Agent SDK, Codex SDK and OpenCode providers, with `skill-used` assertions |
| [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) | Subagent-based runs, benchmark aggregation, review viewer |
| [skills-ref](https://github.com/agentskills/agentskills) | Spec validation (`skills-ref validate`) |
| MLflow | Persistent experiment tracking. A local SQLite store or your own server. |
| SciPy, pytest | Statistics and deterministic tests |

The skill detects what is installed and never installs anything globally without asking.
The verified commands, formats and known failures for each tool are in
[references/backends.md](skill-skill/references/backends.md).

The two scripts need Python 3.9 or newer:

- `scripts/eval_record.py` writes a traceable record for each result. It reads Waza,
  `claude plugin eval` and `benchmark.json` results, and can log to MLflow. Unmeasured
  metrics are marked unavailable, never set to 0.
- `scripts/compare.py` runs paired statistics. It applies exact McNemar, Wilcoxon, a paired
  t-test or bootstrap CIs as the data allows, and declines to test tiny samples.

## Generated repository layout

```text
my-skill/
├── README.md
├── LICENSE
├── .gitignore
├── my-skill/          # the installable skill (more sibling folders for a family of skills)
│   ├── SKILL.md
│   ├── references/    # only if needed
│   ├── scripts/       # only if needed
│   └── assets/        # only if needed
└── evals/             # cases, trigger queries, accepted result summaries
```

Evals live outside the skill folder because installers copy the whole folder. Existing
repositories keep their structure.

## Evaluation and tracking

Each evaluated condition becomes one line in `evals/results/records.jsonl`. A line holds:

- the skill name and version;
- the git commit and dirty flag;
- a content hash of the skill folder;
- the agent and tool versions;
- the model and evaluation set;
- the metrics.

Add `--mlflow` and the same record is logged to the MLflow server in `MLFLOW_TRACKING_URI`,
or to a local `mlflow.db`. Raw transcripts stay out of git, and raw artifacts are uploaded
only with your consent. A public summary carries configuration and aggregate numbers, not
private prompts or outputs.

## Self-evaluation

skill-skill was developed with its own method. The details are in [evals/](evals/): seven
scenarios, run with and without the skill under identical isolated conditions and graded by
deterministic checks plus a blinded judge, and 20 trigger queries.

The setup: Claude Code 2.1.331, agent claude-sonnet-5-5, judge claude-opus-5-5, one run per
arm, November 2026. The final iteration scored:

| | Without skill | With skill |
|---|---|---|
| Mean assertion pass rate, 7 scenarios | 69% | 94% |
| Blinded pairwise preference | 1 | 6 |
| Model spend, 7 scenarios | $1.23 | $6.96 |
| Mean wall time per scenario | 57 s | 167 s |

On triggers, all 10 positive queries activated the skill and none of the 10 near-miss
negatives did (3 runs each).

**Where it helps most.** Without the skill, the agent usually wrote a SKILL.md and stopped,
with no evals, no baseline and "haven't tested it". With it, the agent:

- wrote cases first;
- ran with/without comparisons;
- turned down a skill that should have been a `CLAUDE.md` rule;
- caught a "57% → 95%" pass rate that came from loosened assertions;
- worked without Waza or MLflow, installing nothing globally.

**Where it doesn't.** For a skill that is mostly a well-tested script, both arms produced
equally good scripts. The judge preferred the leaner no-skill result in 2 of 3 iterations.

Three iterations, the per-scenario numbers and every grader change are in
[evals/results/summary.md](evals/results/summary.md).

## Compatibility

- **Format.** Follows the [Agent Skills specification](https://agentskills.io/specification) and validates with `skills-ref`.
- **Agents.** Works with any agent that loads Agent Skills: Claude Code, Codex, GitHub Copilot, Cursor, OpenCode and others.
- **Runners.** How much it can run by itself depends on the runtime. Claude Code has the most complete support. Waza drives the Copilot runtime. Other agents can use Promptfoo or subagent-based runs.
- **Tested on.** Windows 11 with Claude Code 2.1.331, MLflow 3.14 and Python 3.13. Waza 0.42.0 was exercised only with mock runs and `check`.

## Known limitations

- **Small self-evaluation.** One trial per scenario per condition, with one agent model and one runtime. Its results are descriptive, not statistically significant, and the blinded pairwise verdict flipped between iterations on one scenario.
- **Evaluation costs model spend.** Compared with simply writing the skill, it costs about 5–6× in our runs: about $0.6 for a simple new skill, $1.3 for changing a released one, and $2.6 when tools are missing and need workarounds.
- **Waza needs Copilot.** It has no Claude Code engine, so Claude Code users get `claude plugin eval` or `claude -p` recipes instead. Its `copilot-sdk` engine unpacks about 350 MB into the user profile.
- **Shell-tool evals on native Windows.** `claude plugin eval` cannot grant shell tools there; use WSL or the `claude -p` recipe.
- **Untested here:** Promptfoo agent providers and Waza live (non-mock) runs. Both are documented from their sources.
- **Weakest isolation.** Subagent-based baselines in a session that has other skills installed are not fully isolated. The skill says so in its report.

## License

MIT License. See [LICENSE](LICENSE).

---

Made by [wyc79](https://wyc79.github.io/). More independently maintained skills are listed on the portfolio.

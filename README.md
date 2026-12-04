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
tools leave a gap, it adds three small scripts.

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

| Step | What happens | Instructions |
|---|---|---|
| 0. Depth and metrics | Quick, Standard or Research, and which optional metrics to measure. | `scope.md`, `metrics.md` |
| 1. Necessity | Is a skill the right tool? Always-on rules belong in `AGENTS.md`/`CLAUDE.md` or linter config; things the model already does need no skill; existing skills get reused. | `scope.md` |
| 2. Specification | Requirements with IDs (cited back to your requirements doc, if any), triggers and near-miss non-triggers, constraints, measurable acceptance criteria. Untestable or open items are flagged, not decided. | `scope.md` |
| 3. Eval cases | Written before any implementation: normal, edge, invalid input, constraints, negative triggers, multi-turn and multi-skill where relevant. Each case names the requirements it checks. Holdout split. | `cases.md` |
| 4. Baseline | The same cases without the skill (and with the last release, when changing one), isolated from the skill's files. | `running.md` |
| 5. Implementation | A short, spec-valid SKILL.md aimed at the failures the baseline showed, with detail in per-task references. | `authoring.md` |
| 6. Runs | The current version on the cases. Between release candidates only the cases an edit can affect; for a release candidate all of them, against the last release. Stored runs with a matching fingerprint are reused. | `running.md` |
| 7. Grading | Deterministic checks → execution → rubric judge → human, cheapest reliable first. Pairwise judging only for release candidates. | `grading.md` |
| 8. Record and analyze | One JSONL record per run, with commit, environment and metrics. Optionally MLflow. Tests matched to the data, or descriptive statistics when the sample is small. | `tracking.md` |
| 9. Gate and release | Criteria fixed in advance, never weakened to pass. Total cost of quality, not just tokens. Nothing pushed or published without your go-ahead. | `release.md` |

`SKILL.md` holds what must happen at each step: the decisions, the required outputs, and
four rules that hold throughout. How to do each step lives in its own reference under
[skill-skill/references/](skill-skill/references/), written to stand alone. An agent can
then hand a step to a subagent as a single file, and read only the runner recipe for its own
runtime.

The split took one failed attempt. A first version moved everything into references and
left SKILL.md as a bare list of links. The agent often skipped the references, so the
must-do items regressed. The skill now teaches the rule that this taught: an agent reads a
reference only when it decides to, so whatever it must do even without opening one stays in
SKILL.md.

## Evaluation depths

| Depth | For | Involves |
|---|---|---|
| Quick | simple, low-risk skills | 3–5 cases, 1 run each with and without the skill, local JSONL record |
| Standard | maintained or public skills | 8–15 versioned cases, holdout split, 3 runs, previous-version comparison, trigger evals, release gate |
| Research | high-risk or experimental skills | repeated trials, multiple models, independent validation set, statistics, MLflow |

The agent recommends one and you can override it. Simple skills stay simple.

## Metrics you can switch on

Pass rate with and without the skill, trigger accuracy, cost and time are always measured.
On top of that the agent offers a menu, recommends defaults for the chosen depth, and lets
you decide:

| Metric | Tells you | Default (Quick / Standard / Research) |
|---|---|---|
| Requirement coverage | How many requirements have a test; which have none | if you have a requirements doc / on / on |
| Code coverage | Which lines and branches of the skill's scripts the tests run | off / on if the skill has scripts / on |
| Mutation score | Whether the tests catch bugs injected into the scripts | off / offered / on if the skill has scripts |
| Skill-specific | Whatever makes this skill good, e.g. precision and recall of a reviewer's findings | proposed for you to pick |

Whatever is measured goes into the record and, if you use it, MLflow. What is switched off
is reported as "not measured", never as 0. Coverage is a diagnostic, not proof. This repo's
own `compare.py` had 89% line coverage while its tests caught only 54% of injected bugs,
until targeted tests were added.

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
| coverage.py / pytest-cov | Code coverage of bundled scripts (JSON and Cobertura XML reports) |
| cosmic-ray, mutmut | Mutation testing. cosmic-ray works on native Windows; mutmut needs Linux, macOS or WSL. |

The skill detects what is installed and never installs anything globally without asking.
The verified commands, formats and known failures are in one file per runtime under
[skill-skill/references/](skill-skill/references/): `backend-claude-code.md`,
`backend-waza.md` (GitHub Copilot only), `backend-promptfoo.md` and `backend-subagents.md`,
plus `validation.md` for skills-ref and `waza check`. An agent reads only the file for its
runtime.

The three scripts need Python 3.9 or newer:

- `scripts/eval_record.py` writes a traceable record for each result. It reads Waza,
  `claude plugin eval` and `benchmark.json` results, coverage.py JSON, Cobertura XML and
  requirement-trace reports, and can log to MLflow. Unmeasured metrics are marked
  unavailable, never set to 0.
- `scripts/req_trace.py` traces requirement IDs to eval cases and unit tests. It reports
  requirement coverage, untested requirements, out-of-scope items and dangling references.
- `scripts/compare.py` runs paired statistics. It applies exact McNemar, Wilcoxon, a paired
  t-test or bootstrap CIs as the data allows, and declines to test tiny samples.

## Generated repository layout

```text
my-skill/
├── README.md
├── LICENSE
├── .gitignore
├── .gitattributes     # shell scripts and hooks keep LF
├── AGENTS.md          # what this is, the check, set-up once per clone, the workflow line
├── CLAUDE.md          # @AGENTS.md, so Claude Code reads it
├── tools/check.sh     # skills-ref on every skill folder, then the tests
├── .githooks/pre-commit
├── .github/workflows/check.yml
├── my-skill/          # the installable skill (more sibling folders for a family of skills)
│   ├── SKILL.md
│   ├── references/    # only if needed
│   ├── scripts/       # only if needed
│   └── assets/        # only if needed
├── tests/             # unit tests for the scripts, if any
└── evals/             # cases, trigger queries, accepted result summaries
```

Evals live outside the skill folder because installers copy the whole folder. The check runs
on every commit and in CI, so a broken front matter is caught even when the skill did not
load for the edit. Existing repositories keep their structure; the check is proposed there.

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

skill-skill was developed with its own method. The details are in [evals/](evals/).

- **Scenarios.** 15 scenarios, run with no skill (A), the previous release (B) and the
  current version (C) under identical isolated conditions. Three of them come from failures
  reported while evaluating another skill.
- **Grading.** Deterministic checks plus a blinded judge.
- **Triggers.** 24 trigger queries, run among 8 other installed skills, with a fixture
  workspace for each query about existing code.

The setup: Claude Code 2.1.335, agent claude-sonnet-5-5, judge claude-opus-5-5, December 2026,
3 runs per scenario for B and C. Results for v0.5.0, released from its second candidate,
which met the release gate under checks version 8 (below). v0.4.0 stopped at its fifth
candidate and was not released; v0.5.0 carries it forward.

| | A: no skill | B: v0.3.0 | C: v0.5.0 |
|---|---|---|---|
| Mean score (assertions passed), 15 scenarios | 60% | 78% | 90% |
| Deterministic checks, 15 scenarios | | | above B on 11, equal on 4, below on none |
| Repository check wired (AGENTS.md, CLAUDE.md, hook, CI), 7 scenarios | 0 of 7 runs | 0 of 21 | 19 of 21 |
| Blinded pairwise: C preferred over B | | | 9 of 15, 2 ties |
| Model spend | $2.02 (15 runs) | $13.59 (45 runs) | $22.02 (45 runs) |
| Triggers, 24 queries | | 23/24 | 23/24 |

- **C vs A.** C is better by +0.30 on mean score (Wilcoxon p = 0.003, 95% CI [0.18, 0.43]).
- **C vs B.** C is better by +0.12 (p = 0.002, 95% CI [0.07, 0.18]).
- **The repository check.** Candidate 1 wired it in 14 of 21 runs. Most of its misses
  replaced skills-ref with a hand-written parser, and two wrote a `CLAUDE.md` that does not
  import `AGENTS.md`. Candidate 2 states both rules in SKILL.md and wires it in 19 of 21,
  at least 2 of 3 on each scenario.
- **Checks version 8.** One wired hook named its check script from the top of the git work
  tree, and the grader looked for it elsewhere. Version 8 fixes that lookup. It was made after
  the results, and under version 7 one scenario has 1 of 3, which would fail the gate.
- **What v0.4.0 fixed.** On a fix not yet being released, C runs only the edited version and
  compares with stored results. It checks its own examples for answers planted in the eval
  cases, gives trigger queries about existing code a fixture, and falls back to subagent runs
  when the nested `claude` CLI is blocked.
- **Triggers.** v0.3.0 misses the new one-line description edit (0/5; C 8/8). Both versions
  fire 5 of 10 runs on one holdout positive.
- **Cost.** C costs about 60% more than B. Part of that is the subagent fallback, which runs
  the cases instead of skipping them when the nested `claude` CLI is blocked. Part is the
  repository check (candidate 1: +30%). Cost per scenario varies a lot from run to run.
- **Runtime.** Claude Code 2.1.335 changed the runs (background subagents, wakeups, lower
  cost), so A and B were re-run on it. The v0.3.0 figures below, from 2.1.332, are not
  comparable with these.

v0.3.0 against v0.2.0, for the record (Claude Code 2.1.332): pass rates of 68% for A, 92% for
B (v0.2.0) and 97% for C (v0.3.0), with C preferred over B in 4 of 11 scenarios.

**Where it helps most.** Without the skill, the agent usually wrote a SKILL.md and stopped,
with no evals, no baseline and "haven't tested it". With it, the agent:

- wrote cases first;
- ran with/without comparisons;
- turned down a skill that should have been a `CLAUDE.md` rule;
- caught a "57% → 95%" pass rate that came from loosened assertions;
- checked its own examples for answers planted in the eval cases, and gave trigger queries
  about existing code a fixture;
- worked without Waza or MLflow, installing nothing globally;
- traced a PRD's requirements to tests, keeping the out-of-scope item and the untestable item
  apart.

**Where it doesn't.** For a skill that is mostly a well-tested script, both arms produce
equally good scripts, and the judge has sometimes preferred the leaner no-skill result. When
a user explicitly asks for code coverage in MLflow, v0.1.0 already did that as well as v0.2.0.

Every iteration, the per-scenario numbers and every grader change are in
[evals/results/summary.md](evals/results/summary.md).

## Compatibility

- **Format.** Follows the [Agent Skills specification](https://agentskills.io/specification) and validates with `skills-ref`.
- **Agents.** Works with any agent that loads Agent Skills: Claude Code, Codex, GitHub Copilot, Cursor, OpenCode and others.
- **Runners.** How much it can run by itself depends on the runtime. Claude Code has the most complete support. Waza drives the Copilot runtime. Other agents can use Promptfoo or subagent-based runs.
- **Tested on.** Windows 11 with Claude Code 2.1.331, 2.1.332 and 2.1.335, MLflow 3.14 and Python 3.13. Waza 0.42.0 was exercised only with mock runs and `check`.

## Known limitations

- **Small self-evaluation.**
  - Three trials per scenario for B and C and one for A, one agent model, hand-picked
    scenarios.
  - Results move with the runtime version. Compare arms only on the same Claude Code version.
  - Blinded pairwise verdicts flipped between iterations on some scenarios.
  - Only two holdout scenarios are left. Two shaped v0.3.0 and one shaped v0.4.0, so they
    became dev cases. The fresh holdout, rename-skill, was written after the last v0.4.0
    edit. There is no untouched holdout for the requirement-coverage feature.
  - Up to v0.3.0, several examples in the skill's references reused the planted answers of
    its own eval fixtures: the meeting-notes date pair, the "short and readable"
    requirement, the release-notes metric and the support-ticket fields. B's scores in the
    v0.4.0 comparison include them. v0.4.0 replaces the examples and greps for planted values
    before each round.
- **Loading on small edits.** For a one-line description edit with full tools, skill-skill
  loaded in 7 of 14 runs with the current description, and in 0 of 4 with v0.3.0's. For
  renaming a skill it loaded in none of 12 runs, with either description. When it does not
  load, its validate-after-edit rule does not apply. The trigger eval shows 8 of 8, because
  it limits tools to Skill, Read, Glob and Grep, so the agent cannot make the edit itself.
  That is why the repositories skill-skill builds run `skills-ref validate` from a pre-commit
  hook and CI. A repository without that check has nothing to catch the break.
- **References are read only when the agent decides to.** The must-do items therefore stay in SKILL.md (see Lifecycle). Detail that lives only in a reference can still be skipped.
- **Evaluation costs model spend.** Compared with simply writing the skill, it costs about 5–6× in our runs: about $1 for a simple new skill, $1–2 for changing a released one, and $2.4 when tools are missing and need workarounds. Mutation testing adds machine time (about 6 minutes for 187 mutants), not model spend.
- **Skill-specific metrics.** The agent sometimes builds skill-specific checks into its grader without presenting them to the user as metrics to choose.
- **Waza needs Copilot.** It has no Claude Code engine, so Claude Code users get `claude plugin eval` or `claude -p` recipes instead; for them Waza is useful only for `waza check` and `waza spec verify`. Its `copilot-sdk` engine unpacks about 350 MB into the user profile.
- **Shell-tool evals on native Windows.** `claude plugin eval` cannot grant shell tools there; use WSL or the `claude -p` recipe.
- **Untested here:** Promptfoo agent providers and Waza live (non-mock) runs. Both are documented from their sources.
- **Weakest isolation.** Subagent-based baselines in a session that has other skills installed are not fully isolated. The skill says so in its report.

## License

MIT License. See [LICENSE](LICENSE).

---

Made by [wyc79](https://wyc79.github.io/). More independently maintained skills are listed on the portfolio.

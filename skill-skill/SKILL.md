---
name: skill-skill
description: Builds, evaluates and maintains Agent Skills test-first. Use when creating or editing a skill (SKILL.md), turning a repeated workflow into a skill, fixing a skill that is ignored or misfires, writing evals or regression tests for a skill, checking whether a skill helps, comparing skill versions before release, or deciding whether to keep one. Not for evaluating ML models or app code, installing skills, or prompt editing.
license: MIT
compatibility: Any Agent Skills runtime. Scripts need Python 3.9+; SciPy and MLflow are optional. Uses Waza, Claude Code, Promptfoo or skills-ref when present.
metadata:
  version: "0.2.0"
---

# skill-skill

Treat a skill like code: write the evaluation before the skill, measure it against a
no-skill baseline under identical conditions, record the result, and release on evidence.
Reuse existing tools for every step; build nothing the task does not need.

## What "done" means

The work is finished when each item exists, or is explicitly marked *not applicable* or
*not verified* in the final report:

1. **Necessity verdict** — why a skill, rather than the model alone, an existing skill or
   tool, or project instructions (Step 1).
2. **Spec** — requirements with IDs, activation and non-activation conditions, inputs and
   outputs, constraints, measurable acceptance criteria, and the chosen metrics (Steps 0, 2).
3. **Eval cases, written before the skill** — `evals/evals.json`, plus
   `evals/trigger_queries.json` (Step 3).
4. **Baseline result** — the same cases run without the skill, and against the previous
   version when one exists (Step 4).
5. **The skill** — spec-valid, in the repository layout below (Step 5).
6. **Comparison result**, recorded with commit and environment (Steps 6–8).
7. **Final report** in the format at the end of this file.

## Step 0 — Choose a depth

| Depth | Use when | Requires |
|---|---|---|
| **Quick** | Simple, low-risk, personal or small-team skill | 3–5 cases incl. ≥1 negative trigger; 1 run per case per condition; deterministic checks or a short rubric; JSONL record |
| **Standard** | Maintained or publicly shared skill; any change to a released skill | 8–15 versioned cases with a holdout split; 3 runs per case; previous-version comparison; trigger evals (8–10 positive, 8–10 near-miss negative); release gate |
| **Research** | High-risk, expensive, or experimental skill | Standard, plus 5+ runs, multiple models, an independent validation set, statistics (`scripts/compare.py`), MLflow tracking |

State the depth and a one-line reason. The user may override it, and a stated budget
caps the number of runs. Never turn a simple SKILL.md into an infrastructure project.

**Pick the metrics with the user.** Pass rate per arm, trigger accuracy, cost and time are
always measured. Then offer the optional menu: **requirement coverage**, **code coverage**
of bundled scripts, and **mutation score**. Use the defaults per depth in
[references/metrics.md](references/metrics.md). Propose one to three **skill-specific**
metrics as well, saying how each would be measured: precision and recall of a reviewer's
findings, or the share of commits grouped correctly in release notes. The user switches
items on or off. If they cannot be asked, use the defaults and say so. A metric that is
not run is reported as not measured.

## Step 1 — Is a skill the right tool?

| Situation | Better than a new skill |
|---|---|
| A rule that must hold every time ("whenever you write Python here, always…") | Project instructions (`AGENTS.md` / `CLAUDE.md`) plus formatter or linter config. Skills load on demand, so an always-on convention would be skipped whenever the skill does not activate. |
| The model already does it well | Nothing. Probe 2–3 representative prompts without any skill first; if a skill is still needed, target only the failures you saw. |
| An existing skill or tool covers it | Reuse or extend it. Check installed skills and `npx skills find <keywords>`. |
| One-off task | Just do the task. |

If a skill is not warranted, say so with the evidence. Implement the lighter alternative
when it clearly serves the user's intent; otherwise propose it. Build the skill anyway
only if the user insists after hearing why.

## Step 2 — Specify

Write down, briefly: purpose; activation triggers and near-miss non-triggers; inputs and
outputs; constraints and non-goals; dependencies and permissions; failure handling; and
acceptance criteria phrased as checks that can fail ("every action item names exactly one
owner from the transcript", not "good summaries"). Quick: a "Scope" section in the
README. Standard and Research: `evals/requirements.md`.

Give every requirement an ID (`R1`, or the source's own `REQ-3`). If the requirements come
from a document, cite the section each came from and put excluded items under an "Out of
scope" heading. Flag anything that cannot be tested as written ("short and readable") and
propose a measurable version. List open questions instead of deciding them.

## Step 3 — Write the evals first

- Put them in `evals/` at the repository root, **outside** the skill folder. Installers such
  as `npx skills add` copy the whole skill folder, so anything inside it ships to every user.
- Use the Agent Skills format, plus `split` and the requirement IDs each case checks:
  `{"skill_name": "...", "evals": [{"id", "prompt", "files", "expected_output", "assertions", "split", "requirements": ["R1"]}]}`.
- Cover normal use, edge cases, invalid or incomplete input, explicit user constraints, and
  known failure modes.
- If the skill holds a conversation (asks questions, gathers information), single-reply
  cases are not enough. Save each simulated user as a file, `evals/profiles/<name>.md`,
  holding the facts they know, what they volunteer, and their answer style. Write cases
  that play the whole conversation, with a simulator agent answering only from the profile:
  `{"id": "terse-user", "profile": "evals/profiles/terse.md", "prompt": "help me pack",
  "max_turns": 6, "assertions": ["never asks for a fact the user already gave", ...]}`.
  Details are in [references/evaluation.md](references/evaluation.md).
- If the skill ships with sibling skills, add activation-conflict cases.
- Prefer assertions that code can check (file exists, field present, tests pass, regex).
  Use rubric assertions for the rest.
- Trigger queries go in `evals/trigger_queries.json` as `[{"query", "should_trigger"}]`.
  Make negatives near-misses that share keywords but need something else.
- Mark about a third of cases `"split": "holdout"`. Iterate on `dev` only, and run the
  holdout once before release.

## Step 4 — Run the baseline

Run the same cases without the skill. Everything else must be identical to the with-skill
run: prompt, files, model, tools, permissions, budget and grading. The baseline agent must
not be able to see the skill — not installed, not in its working directory or any parent
directory, not in its conversation. Detect what is available before choosing a runner
(`waza --version`, `claude --version`, `promptfoo --version`). Never install anything
globally without asking; project-local installs (a venv, a downloaded binary in a scratch
directory) are fine.

| Agent runtime | Runner | Baseline arm |
|---|---|---|
| GitHub Copilot (or Copilot SDK with your own key) | Waza `waza run … --baseline` | built in |
| Claude Code on macOS or Linux | `claude plugin eval --ablation with-without` | built in |
| Claude Code on any OS | `claude -p --setting-sources project` in fresh temp workspaces | same flags, skill not copied in |
| Claude Agent SDK, Codex SDK, OpenCode | Promptfoo agent providers | a provider without the skill |
| Anything with subagents | Fresh subagents, one per case per arm | a subagent not given the skill (weakest isolation; say so) |

Exact commands, file formats and known failures are in
[references/backends.md](references/backends.md). Save every arm's raw outputs under
`evals/runs/<iteration>/<case>/<arm>/`, gitignored, so the comparison can be re-read.
Save them verbatim, as the agent produced them: not summaries, and never written by you
on the arm's behalf. If the baseline already meets the acceptance criteria, go back to
Step 1.

## Step 5 — Write the skill

```text
<repo>/                     # one repo per skill or per family of related skills
├── README.md  LICENSE  .gitignore   # new repos: all three; MIT unless the user names another
├── <skill-name>/           # the installable unit; add more sibling folders for a family
│   ├── SKILL.md
│   ├── references/         # only if needed: detail loaded on demand, one level deep
│   ├── scripts/            # only if needed: deterministic steps
│   └── assets/             # only if needed: templates or files used at runtime
└── evals/                  # evals.json, trigger_queries.json, results/ (raw runs gitignored)
```

- Frontmatter: `name` matches the folder (1–64 chars, `a-z0-9-`, no leading, trailing or
  double hyphen). `description` (≤1024 chars) says what the skill does and when to use
  it, with trigger phrases and exclusions. Optional fields: `license`, `compatibility`,
  `metadata` (put `version` here), `allowed-tools`.
- Body under 500 lines (about 5k tokens). Write instructions that fix the failures the
  baseline showed, and nothing the model already does. Deterministic work goes in
  `scripts/`, called through an interpreter (`python scripts/x.py`). Create no empty
  folders or placeholders.
- Every bundled script gets unit tests that live outside the skill folder (`tests/`) and
  are run before you report. When a skill is mostly a script, those tests are the main
  evidence. Agent runs then only check that the agent calls the script correctly.
- A new skill always gets the layout above. Inside an existing project, put that layout in
  a new subfolder (`<skill-name>-skill/`) instead of adding files to the project root.
- Changing an existing skill repository keeps its layout. Add only the files the change
  needs. A missing LICENSE, requirements file or trigger set is something to suggest, not
  to add unasked. Never migrate, merge or move projects without explicit authorization.
- Validate with `skills-ref validate <skill-dir>` or `waza check <skill-dir>` (setup in
  backends.md). If neither is available, check the rules above by hand and say so.

## Step 6 — Evaluate and compare

| Condition | Skill | Answers |
|---|---|---|
| **A** baseline | none | — |
| **B** previous | last accepted version, checked out outside the repo (`git worktree add <tmp-dir>/prev <tag>`) | C vs B: did this change improve it? |
| **C** current | this version | C vs A: does the skill add value? B vs A: does the old one still? |

Use a fresh context and a clean workspace for every run. Repeat runs as the depth requires.
Before you start, state the run count (cases × arms × repeats) and spend repeats where the
uncertainty is. When changing an existing skill, C vs B is the main comparison, and A
needs one run per case.
Record seeds only where the runner supports them, and never claim a seed makes an agent
run reproducible. Run trigger queries with the skill installed and other skills present.

## Step 7 — Validate results

Use the cheapest reliable check first:

1. deterministic assertions and structure checks;
2. execution: run the code, the tests, the produced script;
3. semantic similarity, as a diagnostic only, never as proof of correctness;
4. an LLM judge with an explicit rubric, an independent context, blinded A/B labels and
   quoted evidence;
5. human review for subjective or ambiguous cases.

For coding skills, compile, run and test the output; never score proxies like comment
density. Code coverage and mutation score, when chosen, say how strong the tests of
bundled scripts are. They do not prove the code correct. A file can show 89% line
coverage while its tests miss half of its injected bugs. Report regressions by type:
**skill** (behaviour), **artifact** (output quality), **trigger** (activation),
**integration** (conflicts with other installed skills).

## Step 8 — Record

```bash
python scripts/req_trace.py --requirements evals/requirements.md --evals evals/evals.json \
  --tests "tests/*.py" --out evals/results/req-trace.json          # if requirement coverage is on
python scripts/eval_record.py --skill <skill-dir> --condition current \
  --results <backend result file> --results evals/results/req-trace.json --results coverage.xml \
  --param model=<model id> --param eval_set=evals/evals.json@<commit>
```

This appends identity (name, version, commit, dirty flag, content hash), environment, the
parameters and the metrics to `evals/results/records.jsonl`. It reads the result files of
Waza, `claude plugin eval` and `benchmark.json`; coverage.py JSON; Cobertura XML; and
`req_trace.py` reports. Pass any other metric, such as `mutation_score`, with
`--metric name=value`.
Record each run as soon as it finishes, under the version and content hash that actually
ran. If you revise the skill mid-evaluation, earlier runs keep their old label; re-run
them, or report them as a separate version. Never relabel them as the final version.
Metrics that were not measured are listed as `unavailable`, never written as 0. Add
`--mlflow` only when the user wants MLflow tracking. `--log-artifact` uploads raw results,
which may contain private data, so it needs the user's consent. Never fabricate a number.
Commit accepted summaries under `evals/results/` and keep raw transcripts out of git.

## Step 9 — Analyze

Quick: a per-case table with pass rates, tokens and time is enough. Standard and Research:
`python scripts/compare.py rows.jsonl --a baseline --b current --metric passed`. It picks
the test for the data type (exact McNemar for paired binary outcomes, Wilcoxon or paired t
for continuous ones, a bootstrap CI for the mean difference) and reports descriptive
statistics only when the sample is too small for a test. Waza already reports bootstrap
CIs within a run, so reuse them. Details: [references/tracking.md](references/tracking.md).

## Step 10 — Quality gate

Fix the criteria before looking at results. Recommend release only if all of these hold:
critical requirements pass; required deterministic tests pass; no unacceptable regression
against B; C beats A by a margin that matters, or does something A cannot; positive
triggers fire and negatives do not; user constraints hold; dependencies and permissions
are documented; and results are traceable to a commit. If fewer runs were made than the
depth requires, the verdict is at most **provisional**, and the report says which runs
are still owed.

Judge cost by **total task cost**: model spend, time, retries, human corrections and
failure risk, not tokens alone. A skill that spends more tokens but removes rework can
win. Count corrective interventions separately from confirmations the user should give.

Never remove a case, loosen an assertion or swap a grader to make a version pass. If the
criteria really must change, change them in their own commit with a reason, re-run **both**
versions under the new criteria, and compare only like with like. A pass rate measured on
a different eval set is not a comparison.

If a run fails, read the transcripts, revise and re-run within the iteration budget
(Quick 2, Standard 3–5), then report what still fails. If evaluation could not run, label
the skill **unverified** and list exactly what was not run.

## Step 11 — Release and maintain

- README: what the skill does, install (`npx skills add <owner>/<repo>`, or copy the skill
  folder into the agent's skills directory), a usage example, supported agents,
  dependencies and permissions, known limitations, and an evaluation summary (model,
  date, case count, runs, A/B/C results).
- Never push, tag, publish or create a release without the user's explicit go-ahead.
- Keep accepted results for later regression comparisons. Turn each real-world failure into
  a case that fails on the current version before you fix it.
- After a model upgrade, re-run A against C. If A has caught up, simplify or deprecate.

## Final report format

```text
Depth: <Quick|Standard|Research> — <reason>
Verdict: <release | provisional | revise | not needed | unverified> — <one line>
Runner: <backend + version>, model <id>, runs per case <n>
| Case | Split | A no skill | B previous | C current | Checked by |
Cost (A → C): tokens, time, $   ("n/a" when not measured, never 0)
Metrics: requirement coverage <x/y, untested IDs> · code coverage <%> · mutation score <%>
         · <skill-specific> — each "not measured" if switched off
Not verified: <everything that was not run>
Recorded: evals/results/records.jsonl @ <commit>[+dirty]
```

## Red flags

| Thought | Reality |
|---|---|
| "The skill is clearly better; a baseline is overkill." | Without A there is no evidence. Quick depth makes A cheap. |
| "I'll write evals after the skill works." | Evals written afterwards test what was built, not what was needed. |
| "Pass rate went up, ship it." | First check whether the cases, assertions or graders changed. |
| "Couldn't measure tokens, I'll put 0." | Write `unavailable`. |
| "Waza and MLflow are missing, so I'll install them globally." | Ask first, or use the local fallback and say what is missing. |
| "A Quick skill deserves CI, Docker and a dashboard." | It doesn't. |

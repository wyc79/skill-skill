---
name: skill-skill
description: Builds, evaluates and maintains Agent Skills test-first. Use when creating or editing a skill (SKILL.md), turning a repeated workflow into a skill, fixing a skill that is ignored or misfires, writing evals or regression tests for a skill, checking whether a skill helps, comparing skill versions before release, or deciding whether to keep one. Use it even for a one-line edit to a skill's description, because an unchecked edit can break the front matter and stop the skill from loading. Not for evaluating ML models or app code, installing skills, or prompt editing.
license: MIT
compatibility: Any Agent Skills runtime. Scripts need Python 3.9+; SciPy and MLflow are optional. Uses Waza, Claude Code, Promptfoo or skills-ref when present.
metadata:
  version: "0.5.0"
---

# skill-skill

Treat a skill like code: write its evaluation first, measure it against a no-skill
baseline under identical conditions, record the result, and release on evidence. Reuse
existing tools, and build nothing the task does not need.

Each step below says what must happen, and links a reference that explains how. Read the
reference when you do the step. To hand a step to a subagent, give it that reference's
path and the step's inputs, not this file.

## How much of this to use

Decide this first, from the request. Many requests need only part of the workflow.

| Request | Do | Skip |
|---|---|---|
| An edit to the front matter only (description, name, metadata) | Make the edit and validate (step 5). If the description changed, run the trigger eval (step 6). | New cases and agent runs |
| A fix not being released yet, or a check between release candidates | Run only the edited version, on the cases the change can affect, and compare with the stored results (steps 6–8). | The baseline, the last release and pairwise judging |
| A release candidate | Steps 3–9 at the chosen depth. | |
| A new skill, or whether a skill helps or should be kept | Every step, from 0. | |

## Depth

| Depth | Use when | Requires |
|---|---|---|
| **Quick** | Simple, low-risk, personal or small-team skill | 3–5 cases incl. ≥1 negative trigger; 1 run per case per arm; deterministic checks or a short rubric; JSONL record |
| **Standard** | Maintained or publicly shared skill; any change to a released skill | 8–15 versioned cases with a holdout split; 3 runs per case; comparison with the last release; trigger evals (8–10 positive, 8–10 near-miss negative); release gate |
| **Research** | High-risk, expensive or experimental skill | Standard, plus 5+ runs, several models, an independent validation set, statistics, MLflow |

State the depth with a one-line reason. The user may override it. Never turn a simple
skill into an infrastructure project.

## Steps

**0. Depth and metrics** ([scope.md](references/scope.md))

- Recommend a depth. Offer the optional metrics in [metrics.md](references/metrics.md).
- Propose one to three metrics specific to this skill, and say how each is measured.
- The user chooses. If they cannot be asked, use the defaults and say so.

**1. Is a skill the right tool?** ([scope.md](references/scope.md)) Decide this before
building anything.

| Situation | Instead of a skill |
|---|---|
| A rule that must hold every time | Project instructions (`AGENTS.md`, `CLAUDE.md`) or linter config. A skill loads only when it triggers. |
| The model already does it | No skill. |
| An existing skill or tool covers it | Reuse that skill or tool. |
| A one-off task | Do the task. |

If a skill is not warranted, say so with the evidence and offer the lighter alternative.
Build the skill only if the user insists after hearing why.

**2. Specify** ([scope.md](references/scope.md))

- Write requirements with IDs, and acceptance criteria phrased as checks that can fail.
- When the requirements come from a document:
  - cite the source of each requirement;
  - mark out-of-scope items;
  - flag the ones that cannot be tested as written;
  - list open questions instead of deciding them.

**3. Write the eval cases, before the skill** ([cases.md](references/cases.md))

- Put `evals/evals.json` and `evals/trigger_queries.json` at the repository root, outside
  the skill folder.
- Include near-miss negative triggers.
- A skill that asks questions needs multi-turn cases with simulated user profiles, at every
  depth, Quick included. A single reply cannot show whether it stops asking.
- Hold out about a third of the cases.

**4. Run the baseline** ([running.md](references/running.md))

- **Detect tools one at a time.** Check each tool with its own command (`waza --version`,
  `claude --version`, `promptfoo --version`, `python -c "import mlflow"`). If a check
  fails or is blocked, carry on with what is available, and say what was missing.
- **Pick the runner for the agent runtime, and read only its file:**
  - Claude Code: [backend-claude-code.md](references/backend-claude-code.md);
  - GitHub Copilot: [backend-waza.md](references/backend-waza.md);
  - Agent SDK, Codex or OpenCode: [backend-promptfoo.md](references/backend-promptfoo.md);
  - anything else, or when that runner is blocked here (a nested `claude` refused, for
    example): [backend-subagents.md](references/backend-subagents.md). A blocked runner
    is not a reason to skip the runs.
- **Run the cases without the skill.** When changing a released skill, also run them with
  the last release. Keep everything else identical across arms.
- **Save the outputs.** Save each arm's raw outputs verbatim under
  `evals/runs/<iteration>/<case>/<arm>/`, and gitignore that folder. Never write an arm's
  output for it.

**5. Write the skill** ([authoring.md](references/authoring.md))

- **A new skill gets its own repository folder** containing `README.md`, `LICENSE` (MIT
  unless the user names another), `.gitignore`, `AGENTS.md`, a `CLAUDE.md` holding only the
  line `@AGENTS.md`, `<skill-name>/SKILL.md` and `evals/`. Inside an existing project, put
  that folder in a new subfolder.
- **Wire one check into it**, named in `AGENTS.md` and run by a pre-commit hook and by CI:
  skills-ref on every skill folder, then the scripts' tests. See it fail once on a broken
  front matter ([validation.md](references/validation.md)). This skill does not load for
  most small edits, so the repository has to catch them.
  - Install skills-ref in the repository's `.venv`. If it cannot be installed here, keep it
    in the check and CI anyway, and report that the check did not run locally.
  - Never put a hand-written front-matter parser in its place. It misses rules of the
    specification, and one that splits lines accepts a broken front matter.
- **A change to an existing skill keeps its repository's layout.** If the repository has no
  such check, propose one in the report.
- **Scope.** Fix the failures the baseline showed, and nothing more.
- **Scripts.** Give every bundled script unit tests in `tests/`, outside the skill folder.
  Write them for a standard runner (`pytest`, or `unittest` discovery), and run them with
  it before you report.
- **Validate** the folder, and again after every edit to its front matter
  ([validation.md](references/validation.md)).

**6. Run the current version** ([running.md](references/running.md))

- **Check for contamination first.** Before each round, grep the skill for every name, ID
  and answer planted in the eval cases and fixtures. Replace any example that reuses one.
- **Between release candidates:** as in *How much of this to use*.
- **For a release candidate:** run all cases with the depth's repeats, and compare with the
  last release.
- **Reuse** stored runs whose fingerprint matches.

**7. Grade** ([grading.md](references/grading.md)) Use the cheapest reliable check first:

1. deterministic checks;
2. execution;
3. a blinded judge that quotes evidence;
4. a human.

**8. Record and analyze** ([tracking.md](references/tracking.md))

- Append every result to `evals/results/records.jsonl`, with the commit, content hash and
  environment. Do this even when MLflow or Waza is missing.
- Log to MLflow only if the user wants it.

**9. Gate, release, maintain** ([release.md](references/release.md))

- Release only on criteria fixed before the results were seen.
- Fewer runs than the depth requires make the verdict at most **provisional**. If nothing
  could run, the verdict is **unverified**.

For each optional metric that is switched on, read its file when measuring:
[metric-requirements.md](references/metric-requirements.md),
[metric-coverage.md](references/metric-coverage.md),
[metric-mutation.md](references/metric-mutation.md).

## Rules for every step

- Install nothing globally without asking. Project-local installs, such as a venv, are fine.
- Push, tag, publish or release only with the user's go-ahead. Keep raw transcripts,
  credentials and private data out of git, and off remote trackers unless the user agrees.
- Never fabricate a number. A metric that was not measured is `unavailable`, never 0.
- Never weaken criteria to make a version pass: no dropped cases, loosened assertions or
  swapped graders. When a pass rate rises, first check that the cases, assertions and
  graders are unchanged.

## Final report

```text
Depth: <Quick|Standard|Research> — <reason>
Verdict: <release | provisional | revise | not needed | unverified> — <one line>
Runner: <backend + version>, model <id>, runs per case <n>, reused runs <which, from where>
| Case | Split | A no skill | B last release | C current | Checked by |
Cost (A → C): tokens, time, $   ("n/a" when not measured, never 0)
Metrics: requirement coverage <x/y, untested IDs> · code coverage <%> · mutation score <%>
         · <skill-specific> — each "not measured" if switched off
Not verified: <everything that was not run>
Recorded: evals/results/records.jsonl @ <commit>[+dirty]
```

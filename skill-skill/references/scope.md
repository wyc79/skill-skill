# Steps 0–2: depth, necessity, specification

These steps need the user, so run them in the main conversation.

## Step 0: depth and metrics

Pick Quick, Standard or Research from the depth table in SKILL.md, with a one-line reason.
The user may override it, and a stated budget caps the number of runs.

Pass rate per arm, trigger accuracy, cost and time are always measured. Offer the optional
metrics in [metrics.md](metrics.md) with their defaults for the depth. Also propose one to
three metrics specific to this skill, and say how each is measured. The user switches them
on or off. If the user cannot be asked, use the defaults and say so.

## Step 1: is a skill the right tool?

| Situation | Instead |
|---|---|
| A rule that must hold every time ("always use type hints here") | Project instructions (`AGENTS.md`, `CLAUDE.md`) plus linter or formatter config. A skill loads only when it triggers. |
| The model already does it well | Nothing. Try 2–3 representative prompts without a skill first. If a skill is still needed, target only the failures you saw. |
| An existing skill or tool covers it | Reuse or extend it. Check the installed skills and `npx skills find <keywords>`. |
| A one-off task | Do the task. |

If a skill is not warranted, say so and give the evidence. Implement the lighter
alternative when it clearly serves the user; otherwise propose it. Build the skill anyway
only if the user insists after hearing why.

## Step 2: specify

Write down, briefly:

- purpose;
- triggers, and near-miss requests that should not trigger;
- inputs and outputs;
- constraints and non-goals;
- dependencies and permissions;
- failure handling;
- acceptance criteria phrased as checks that can fail: "every action item names exactly
  one owner from the transcript", not "good summaries".

Quick: a "Scope" section in the README. Standard and Research: `evals/requirements.md`.

- Give each requirement an ID: `R1`, or the source's own, such as `REQ-3`.
- When the requirements come from a document:
  - cite the section each one came from;
  - list excluded items under an "Out of scope" heading;
  - flag what cannot be tested as written ("short and readable"), and propose a measurable
    version for the user to confirm;
  - list open questions instead of deciding them.
- When the workflow hands independent tasks to subagents, list each task with its inputs
  and output. Step 5 gives each task its own reference.

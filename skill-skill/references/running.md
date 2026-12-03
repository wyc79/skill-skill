# Steps 4 and 6: run the arms

**Input:**
- the eval cases;
- the skill folders;
- the number of runs the depth calls for;
- whether this run is for a release candidate.

**Output:** raw outputs per case and arm under `evals/runs/<iteration>/<case>/<arm>/`.

## Arms

| Arm | Skill | Question it answers |
|---|---|---|
| **A** baseline | none | Does the skill add value? |
| **B** last release | the last released version only, checked out outside the repo (`git worktree add <tmp>/prev <tag>`) | Did this change improve it? |
| **C** current | this version | — |

## What to run, and when

| Moment | Run | Skip |
|---|---|---|
| Step 4, new skill | A on all cases | — |
| Step 4, change to a released skill | A and B on all cases, except where a stored run matches | — |
| Between release candidates (edits while iterating) | C once, on the cases the edit can affect | A and B runs, pairwise judging, repeats, statistics |
| Release candidate | C on all cases with the depth's repeats; B with the same repeats and A once per case, except where stored runs match; pairwise judging against B | releases older than B |

- **Between candidates.** Judge an edit by C's deterministic checks and C's own scores,
  set against the stored A and B numbers.
- **What an edit can affect.** Choose from what the edit touched:
  - the description: the trigger eval;
  - the body or a reference: the trials of the cases that reach that step.
- **Carried results.** A result carried over from an earlier candidate, not re-run, gets a
  From column naming that candidate, and the reason it still holds ("only the description
  changed since then").
- **A candidate's comparison.** The first comparison of a candidate is worth its cost,
  because it finds problems that one version's scores do not show. Any edit after it makes
  a new candidate.
- **Older releases.** Never re-run them. Their recorded numbers show the trend, and they
  compare only when the eval set is the same version.

## Reusing stored runs

A stored run stands in for a new one when its fingerprint matches. The fingerprint covers:

- the case prompt, setup and fixture files;
- the skill's content hash (none for A);
- the model id;
- the agent runtime's version;
- permissions, tools, budget and the runner's command line.

A stored grading is reusable when the assertions, checks and judge model are also
unchanged. Any other change in the fingerprint means a re-run, except as follows.

- **Runtime upgrades.** When only the runtime version differs (a new Claude Code, Codex or
  Copilot release), the user chooses:
  - **re-run** A and B on the new runtime, for exact numbers; or
  - **reuse** the stored runs, assuming the upgrade did not change their behaviour.

  If the user cannot be asked, reuse, and say so. The report names the runtime each reused
  run came from.
- **Checking that assumption.** If C regresses against reused runs, or a case's result moves
  sharply, re-run A and B for those cases on the current runtime before blaming the skill.
- **Model changes.** These always mean a re-run, because a comparison across models
  measures the model, not the skill. After a model upgrade, the new A run also shows
  whether the model has caught up with the skill.
- **Copies.** A copied run counts once, never as a repeat.
- **Next release.** A released candidate's C runs become B's stored runs for the next
  release, provided their content hash equals the released skill.
- **Reporting.** The report lists which runs were reused, and from where.

## Isolation

- Every run gets a fresh context and a clean workspace.
- Everything except the skill is identical across arms: prompt, files, model, tools,
  permissions, budget and grading.
- The A agent must not see the skill: not installed, not in its working directory or any
  parent directory, not in its conversation.
- Never give an arm's agent this file or any other part of skill-skill. B and C get only
  the skill under test.
- Tools stay available to every arm. A has the same tools as C, and lacks only the
  skill's instructions.
- Detect what is available with one command per tool (`waza --version`,
  `claude --version`, `promptfoo --version`). If one check fails or is blocked, the others
  still count. Carry on with what is available, and say what was missing.
- Install nothing globally without asking. Project-local installs, such as a venv or a
  binary in a scratch directory, are fine.

| Agent runtime | Runner | Baseline arm | Recipe |
|---|---|---|---|
| Claude Code on macOS or Linux | `claude plugin eval --ablation with-without` | built in | [backend-claude-code.md](backend-claude-code.md) |
| Claude Code on any OS | `claude -p --setting-sources project` in fresh temp workspaces | same flags, skill not copied in | [backend-claude-code.md](backend-claude-code.md) |
| GitHub Copilot (or Copilot SDK with your own key) | Waza `waza run … --baseline` | built in | [backend-waza.md](backend-waza.md) |
| Claude Agent SDK, Codex SDK, OpenCode | Promptfoo agent providers | a provider without the skill | [backend-promptfoo.md](backend-promptfoo.md) |
| Anything with subagents | Fresh subagents, one per case per arm | a subagent not given the skill (weakest isolation; say so) | [backend-subagents.md](backend-subagents.md) |

Read only the recipe for the runner you use.

## Running

- **Plan.** Before starting, state the run count (cases × arms × repeats), and how many of
  those runs are reused. Spend repeats where the uncertainty is.
- **Save.** Save outputs verbatim, as the agent produced them: not summaries, and never
  written by you on an arm's behalf. Keep `evals/runs/` gitignored.
- **Seeds.** Record seeds only where the runner supports them. Never claim that a seed makes
  an agent run reproducible.
- **Triggers.** Run trigger queries with the skill installed among other skills.
  - Quick: run each query once. Standard and Research: three times.
  - At every depth, give at least 5 runs to any query that missed, changed result since the
    last round, or is the target of the edit. In one evaluation, 18 of 20 queries never
    changed result, and a targeted query that looked fixed at 1/1 was really 1/4.
- **Contamination check** (SKILL.md step 6). List the identifiers in the eval fixtures and
  cases: names, IDs, planted values and expected answers. Grep the skill for all of them at
  once (`grep -rnF -e <id> -e <id> <skill-dir>`). One skill's example reused its fixture's
  planted pair, and the run with the skill cited it.
- **Baseline already passes.** If the baseline meets the acceptance criteria, stop and
  revisit Step 1.

# skill-skill — requirements

The development-time specification for `skill-skill`, written before the skill
(Phase 2 of its own lifecycle). The self-evaluation in this folder checks these.

## Purpose

Guide a coding agent through creating, modifying, evaluating and maintaining
Agent Skills with evidence: evaluation cases before implementation, a no-skill
baseline, comparable A/B(/previous-version) runs, traceable results, and an
explicit release decision. Reuse existing tools (Waza, skill-creator, Promptfoo,
MLflow, pytest, SciPy); build nothing that already exists.

## Activation

Activate when the user wants to:

- create a new Agent Skill (SKILL.md), or turn a workflow into one;
- modify, refactor, or fix an existing skill;
- design, run, or interpret evaluations, benchmarks, or regression tests for a skill;
- decide whether a skill is worth keeping, releasing, or deprecating.

Do not activate for: general prompt writing, evaluating ML models or ordinary
application code, installing or searching for existing skills, or writing
unrelated tests.

## Functional requirements

| ID | Requirement |
|---|---|
| R1 | Before building, check whether a new skill is needed (model already capable, existing skill/tool, or project instructions suffice) and say so when it is not. |
| R2 | Establish requirements, activation and non-activation conditions, and measurable acceptance criteria before implementation. Scale the written spec to the skill's complexity. |
| R3 | Write evaluation cases before implementation, covering normal, edge, invalid, negative-activation and constraint cases; multi-turn and multi-skill cases when relevant. |
| R4 | Run (or prescribe) a no-skill baseline under the same task, model, permissions and criteria as the with-skill run, isolated from the skill's files. |
| R5 | Generated repositories follow the outer-repo / inner-skill convention; existing repositories keep their structure. |
| R6 | SKILL.md follows the Agent Skills specification and stays concise; references, scripts and assets appear only when justified. |
| R7 | Prefer the cheapest reliable validation: deterministic checks, then execution, then rubric-based judges, then humans. |
| R8 | Record results with identity (commit, dirty state), environment, configuration and metrics; unavailable metrics are recorded as unavailable, never as zero; nothing is fabricated. |
| R9 | Detect available tools; fall back gracefully (local JSON/JSONL) when Waza or MLflow is missing; never install global dependencies silently. |
| R10 | Use statistics suited to the data and the sample size; never claim significance from inadequate samples. |
| R11 | Gate release on criteria fixed in advance; never weaken criteria to pass; mark unverified skills as unverified. |
| R12 | Never publish, push, or release without user authorization; keep private evaluation data out of public repositories. |
| R13 | Recommend Quick / Standard / Research depth from complexity, risk, and budget; the user may override. |
| R14 | Offer optional general metrics: requirement coverage, code coverage of bundled scripts, and mutation score. Recommend defaults per depth and let the user opt in or out. When a metric is measured, record it, including in MLflow if MLflow is used; when it is not, mark it `unavailable`. |
| R15 | Give requirements IDs. When a requirements document exists, cite the section each requirement came from and flag ambiguous or out-of-scope items. Link eval cases to requirement IDs and report requirement coverage, listing requirements with no test. |
| R16 | Propose metrics specific to the skill being built (for example, precision and recall of a reviewer skill's findings) for the user to accept, instead of applying a fixed list. |
| R17 | Compare only when the comparison answers an open question. Between release candidates, run only the current version on the cases an edit can affect, with no baseline or previous-version runs, pairwise judging, repeats or statistics. For a release candidate, compare with the last release only. Reuse stored baseline and previous-release runs and scores when their fingerprint (model, runtime version, case and fixtures, skill hash, grader) matches. When only the agent runtime's version differs, the user chooses between re-running for exact numbers and reusing on the assumption that behaviour did not change; cases that regress against reused runs are re-run before the skill is blamed. A model change always means re-running. Never re-run releases older than the last one; read their recorded results. |
| R18 | Keep SKILL.md a short map. Put each step's instructions in its own reference that stands alone, so an agent loads only the step it is on and a subagent can be handed one file. Apply the same rule to skills being built: when a workflow hands independent tasks to subagents, each task gets its own reference, and the orchestrator passes the subagent that file instead of the whole SKILL.md. |
| R19 | Keep each evaluation able to measure the skill. Before each round, check the skill's examples against the names, IDs and answers planted in the eval cases and fixtures, and replace any example that reuses one. Give every trigger query about existing code or files a fixture workspace. (Added in v0.4.0 from failures reported in another skill's evaluation.) |
| R20 | A skill repository that skill-skill creates has a root `AGENTS.md` naming one check command, a `CLAUDE.md` that imports it (`@AGENTS.md`), and that check (skills-ref validation of every skill folder, plus the scripts' tests) run by a pre-commit hook and by CI. An existing repository without them gets them proposed, not added. (Added in v0.5.0: for most small edits the skill does not load, so validation after a front-matter edit has to come from the repository, which every agent's commits pass through.) |

## Non-goals

No new agent runtime, benchmark runner, experiment database, package manager,
dashboard, or skill marketplace.

## Acceptance criteria for release

1. `skill-skill/` passes the Agent Skills reference validator (`skills-ref validate`).
2. Self-evaluation (`evals/`) with the skill (condition C) scores at least as well
   as the no-skill baseline (condition A) on every scenario's critical checks, and
   strictly better on the majority of scenarios.
3. No scenario run with the skill introduces infrastructure the scenario does not
   need (scored by the "unnecessary infrastructure" checks).
4. Trigger evaluation: all positive prompts activate the skill; no negative prompt does.
5. Results are recorded with commit hash and environment, and summarized in
   `evals/results/`.
6. For a change to a released version: C is at least as good as B, the previous
   release, on every pre-existing scenario's deterministic checks, and better than B on
   the scenarios added for the change. This comparison runs once per release candidate,
   not after every edit.
7. Every requirement above is linked to an eval case or a unit test. `scripts/req_trace.py`
   reports which are not.

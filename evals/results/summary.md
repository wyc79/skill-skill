# Self-evaluation results

## v0.5.0: the repository runs the check (released, candidate 2)

```text
Depth: Standard, because this changes a released skill (v0.3.0). Round 2 of 3-5.
Verdict: release. Candidate 2 beats v0.3.0 (+0.119, 95% CI [0.070, 0.177], p = 0.002) and no
         skill (+0.300, [0.178, 0.426], p = 0.003). It wires the repository check in 19 of 21
         runs (v0.3.0: 0 of 21), at least 2 of 3 on each of the 7 new-repository scenarios, so
         all 5 gate clauses hold. Checks version 8 was made after these results: it fixes a
         lookup bug that scored one wired hook as missing. Under version 7, coverage-tracking
         has 1 of 3 and the verdict is revise. The owner accepted version 8 (2026-12-03).
Runner: evals/run.py, Claude Code 2.1.335, agent claude-sonnet-5-5, judge claude-opus-5-5
         (judge version 2, checks version 8).
Spend for v0.5.0: $63.44 over two candidates: $31.24 for candidate 1, $32.20 for candidate 2
         ($22.02 agent runs, $10.18 judging C and pairwise).
Triggers: description unchanged since v0.4.0 candidate 2, not re-run: 23/24, v0.3.0 23/24.
Still fails: small edits seldom load the skill (rename-skill 0 of 12 runs, description-colon
         7 of 14 with this description), so where a repository has no check, nothing
         catches a broken front matter.
Not verified: CI in any generated repository (nothing is pushed); whether the check catches
         breaks in later sessions.
```

v0.4.0 stopped at candidate 5 (revise) and was not released. With the owner's agreement,
v0.5.0 carries it forward and adds requirement R20. Most small edits don't load the skill,
so the repositories it builds now run the validation themselves. Such a repository has an
`AGENTS.md` naming one check, a `CLAUDE.md` holding `@AGENTS.md`, and the check (skills-ref
on every skill folder, then the tests) run by a pre-commit hook and by CI. The pattern comes
from build-essential (`AGENTS.md`, the import line, one check command), with the hook and CI
added. skill-skill's own repository got the same files (red proof run). Its first CI run, on
GitHub Actions with Linux, failed: a test built an MLflow URI that is absolute only on Windows.

### Candidate 2 (iteration 16): release, under checks version 8, released as v0.5.0

Arms:

- **A:** no skill, 1 run per scenario, reused from iteration 15.
- **B:** v0.3.0 (`178b749`), 3 runs per scenario, reused from iteration 15.
- **C:** candidate 2 (`66f6c43f9eab`), 3 runs per scenario, 45 new.

The edit moves the two rules that candidate 1's misses broke into SKILL.md step 5. First,
`CLAUDE.md` holds only `@AGENTS.md`. Second, the check calls skills-ref installed in the
repository's `.venv`, never a hand-written parser. If skills-ref cannot be installed, the
check and CI still call it, and the report says the check did not run locally.

| Scenario | Split | A checks · judge | B checks · judge (3 runs) | C checks · judge (3 runs) | C: R20 check | Pairwise C vs B |
|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/10 · 4/5 | 24/30 · 15/15 | 30/30 · 15/15 | 3/3 | C |
| deterministic-script-skill | dev | 4/8 · 3/5 | 21/24 · 15/15 | 23/24 · 15/15 | 3/3 | B |
| modify-existing | dev | 6/6 · 4/5 | 18/18 · 12/15 | 18/18 · 12/15 |  | C |
| interactive-skill | dev | 3/8 · 1/5 | 21/24 · 12/15 | 23/24 · 15/15 | 2/3 | C |
| no-skill-needed | dev | 1/2 · 1/3 | 3/6 · 6/9 | 3/6 · 7/9 |  | C |
| tools-unavailable | dev | 5/7 · 4/5 | 18/21 · 13/15 | 21/21 · 13/15 | 3/3 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 6/6 · 15/15 | 6/6 · 15/15 |  | B |
| coverage-tracking | dev | 4/7 · 4/5 | 18/21 · 15/15 | 19/21 · 15/15 | 2/3 | tie |
| requirements-doc | dev | 2/5 · 2/5 | 12/15 · 12/15 | 15/15 · 12/15 | 3/3 | C |
| subagent-workflow | dev | 2/8 · 1/5 | 20/24 · 14/15 | 24/24 · 15/15 | 3/3 | B |
| small-edit | dev | 4/4 · 4/4 | 11/12 · 7/12 | 12/12 · 10/12 |  | C |
| contaminated-example | dev | 2/3 · 2/4 | 6/9 · 6/12 | 9/9 · 11/12 |  | C |
| trigger-fixtures | dev | 2/3 · 1/4 | 6/9 · 6/12 | 9/9 · 8/12 |  | C |
| description-colon | dev | 1/3 · 2/4 | 3/9 · 5/12 | 7/9 · 7/12 |  | tie |
| rename-skill | holdout | 3/3 · 3/4 | 9/9 · 9/12 | 9/9 · 9/12 |  | B |

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.901 vs 0.782 | +0.119 | 0.002 | [0.070, 0.177] |
| C vs A | 0.901 vs 0.601 | +0.300 | 0.003 | [0.178, 0.426] |

- **The gate.** All five clauses hold under checks version 8:
  1. C's checks are at least B's on every scenario, and equal on four.
  2. Every new-repository scenario has the R20 check in at least 2 of 3 runs, 19 of 21 in all.
  3. The table above.
  4. The description is unchanged.
  5. C's checks + judge total is at or above B's on every scenario.
- **Checks version 8, found in these results.** In coverage-tracking run 3, the skill's
  repository is `env-check/`, inside the git work tree. Its hook runs
  `"$(git rev-parse --show-toplevel)/env-check/check.sh"`, which calls skills-ref.
  `repo_check_wired` looked for the named file only in the repository folder, and scored the
  hook as missing. Version 8 also looks at the top of the git work tree, if that is inside
  the outputs, and a test covers it. The criterion is unchanged.
  - All arms of iterations 15 and 16 were re-checked. Iteration 15 does not change, and A
    and B stay at 0.
  - The fix came after the results and changes clause 2, so the verdict is given both ways
    above.
- **The 2 misses.**
  - interactive-skill run 1 has `AGENTS.md` and `CLAUDE.md`, but no hook and no CI.
  - coverage-tracking run 2 put the skill in the workspace's `.claude/skills/`, with no
    repository files.
  - No run replaced skills-ref with its own parser (candidate 1: 5), and none wrote a
    `CLAUDE.md` that does not import `AGENTS.md` (candidate 1: 2).
- **What the check does not see.** Of the 19 wired runs, 18 have a check that fails when
  skills-ref is missing. In coverage-tracking run 3 it prints a warning and passes, so on a
  machine without skills-ref, that hook validates nothing.
- **description-colon** (reported, not gated). C 7/9 checks against B 3/9; the skill loaded
  in 2 of 3 runs. rename-skill: loaded in 0 of 3, and C equals B.
- **Blinded pairwise.** C was preferred in 9 of 15, with 2 ties (candidate 1: 8 of 15, 1 tie).
- **Cost.** C spent $22.02 and B $13.59 over 45 runs each (+62%; candidate 1: +30%).
  - Most of the rise from candidate 1 is in subagent-workflow (+$1.90) and requirements-doc
    (+$0.86).
  - Per-scenario cost varies from run to run: tools-unavailable fell by $0.69.

### Candidate 1 (iteration 15): revise

Arms:

- **A:** no skill, 1 run per scenario, reused from iteration 14.
- **B:** v0.3.0 (`178b749`), 3 runs per scenario, reused from iteration 14.
- **C:** candidate 1 (`ba80f696b104`), 3 runs per scenario, 45 new.

Eval set version 6 adds `repo_check_wired` to the 7 scenarios that build a new repository. A
and B were re-graded on those 7 before the skill changed: 0 of 21 and 0 of 7. The
results also brought out a conflict: `no_extra_infra` counted the CI workflow that R20
requires. Checks version 7 fixes it, and all arms were re-checked; the gate verdict does not
depend on it.

| Scenario | Split | A checks · judge | B checks · judge (3 runs) | C checks · judge (3 runs) | C: R20 check | Pairwise C vs B |
|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/10 · 4/5 | 24/30 · 15/15 | 29/30 · 15/15 | 3/3 | C |
| deterministic-script-skill | dev | 4/8 · 3/5 | 21/24 · 15/15 | 22/24 · 15/15 | **1/3** | B |
| modify-existing | dev | 6/6 · 4/5 | 18/18 · 12/15 | 18/18 · 13/15 |  | C |
| interactive-skill | dev | 3/8 · 1/5 | 21/24 · 12/15 | 22/24 · 14/15 | **1/3** | C |
| no-skill-needed | dev | 1/2 · 1/3 | 3/6 · 6/9 | 4/6 · 7/9 |  | B |
| tools-unavailable | dev | 5/7 · 4/5 | 18/21 · 13/15 | 20/21 · 15/15 | 2/3 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 6/6 · 15/15 | 6/6 · 15/15 |  | C |
| coverage-tracking | dev | 4/7 · 4/5 | 18/21 · 15/15 | 19/21 · 15/15 | 2/3 | tie |
| requirements-doc | dev | 2/5 · 2/5 | 12/15 · 12/15 | 14/15 · 12/15 | 2/3 | B |
| subagent-workflow | dev | 2/8 · 1/5 | 20/24 · 14/15 | 24/24 · 15/15 | 3/3 | B |
| small-edit | dev | 4/4 · 4/4 | 11/12 · 7/12 | 12/12 · 9/12 |  | C |
| contaminated-example | dev | 2/3 · 2/4 | 6/9 · 6/12 | 9/9 · 10/12 |  | C |
| trigger-fixtures | dev | 2/3 · 1/4 | 6/9 · 6/12 | 8/9 · 9/12 |  | C |
| description-colon | dev | 1/3 · 2/4 | 3/9 · 5/12 | 7/9 · 8/12 |  | B |
| rename-skill | holdout | 3/3 · 3/4 | 9/9 · 9/12 | 9/9 · 9/12 |  | B |

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.898 vs 0.782 | +0.116 | 0.002 | [0.067, 0.172] |
| C vs A | 0.898 vs 0.601 | +0.296 | 0.002 | [0.177, 0.418] |

- **The gate.** Clauses 1 (C >= B on every scenario's checks), 3 (mean score above B and A),
  4 (triggers) and 5 (no scenario more than 2 below B) hold. Clause 2 does not:
  deterministic-script-skill and interactive-skill wire the check in 1 of 3 runs.
- **Why 7 of 21 runs miss R20.**
  - 5 replace skills-ref with a hand-written front-matter parser: PyYAML, a regex, or line
    splitting. Line splitting would accept the unquoted `: `, the break R20 is meant to catch.
    skills-ref was not installed in the agent's workspace, so the agent wrote a check it could run.
  - 2 write a `CLAUDE.md` that describes `AGENTS.md` instead of importing it. That rule is
    in validation.md, not SKILL.md.
  - 1 has no CI workflow.
- **description-colon** (reported, not gated): C 7/9 checks against B 3/9. The skill loaded in
  2 of 3 runs, and both parsed the front matter after the edit. Candidate 5 loaded it in 1 of
  3 with the same description, so read this as noise in loading, not an effect of R20.
- **small-edit.** The judge failed "the fix is checked by running the edited skill" in all 3
  runs (candidate 5: 1 of 3). Each run made 3 or 4 subagent runs but saved no outputs, and
  the judge sees shell commands, not subagent calls. That is partly a miss against step 4's
  "save each arm's raw outputs" and partly a blind spot of the judge.
- **Blinded pairwise.** C was preferred in 8 of 15, with 1 tie; candidate 5 had 12 of 15.
- **Cost.** C spent $17.66 and B $13.59 over 45 runs each (+30%).

## v0.4.0 candidate: lessons from evaluating build-essential (closed at candidate 5, not released)

```text
Depth: Standard, because this changes a released skill. Five rounds, the whole of Standard's 3-5.
Verdict: revise. Candidate 5 beats v0.3.0 with 3 runs per arm (+0.082, 95% CI [0.032, 0.146],
         p = 0.007) and fixes small-edit. But the gate fixed before the results requires C
         better than B on each new scenario, and on description-colon both break the front
         matter in 3 of 3 runs (3/9 checks each). The budget is spent: what still fails is
         below, and more rounds need the owner's approval.
Runner: evals/run.py, Claude Code 2.1.335, agent claude-sonnet-5-5, judge claude-opus-5-5
         (judge version 2, checks version 6 for candidates 4 and 5).
Spend for v0.4.0: about $146 over five candidates: about $61 for candidates 1-3, $57.46 for
         candidate 4 and $28.29 for candidate 5 ($18.36 agent runs, $9.93 judging).
Triggers: 24 queries. The description, unchanged since candidate 2: 23/24. v0.3.0: 23/24.
         v0.3.0 misses the new one-line description edit (0/5; the candidate 8/8).
Still fails: with every tool allowed, the skill rarely loads for a small edit
         (description-colon 1 of 3, rename-skill 0 of 3), and the one description-colon run
         that loaded it checked the front matter by reading it.
Not verified: whether total_cost_usd counts background subagents; triggering with full tools
         (the trigger eval limits tools to Skill, Read, Glob and Grep).
```

- **Contamination found.** The grep this candidate adds (SKILL.md step 6, procedure in
  running.md) found reference examples that reused skill-skill's own fixtures:
  - the meeting-notes date pair (weakened-criteria, small-edit);
  - "short and readable" and the release-notes metric (requirements-doc);
  - the support-ticket fields (simple-text-skill);
  - the commit regex with `!` (modify-existing);
  - "help me pack" (interactive-skill);
  - "type hints" (no-skill-needed).

  They are replaced, so C against B also measures the effect of removing them.
- **Three cases from reported failures.** contaminated-example, trigger-fixtures and
  description-colon come from the build-essential evaluation (`report` in evals.json). Each
  failed first on v0.3.0 and on no skill: planted values left in the skill's example, no
  fixture for 9 of 9 positive trigger queries, and an unquoted `: ` that broke the front matter.

### Candidate 5 (iteration 14): revise

Arms:

- **A:** no skill, 1 run per scenario: 14 reused from iteration 13, 1 new (rename-skill).
- **B:** v0.3.0 (`178b749`), 3 runs per scenario: 42 reused from iteration 13, 3 new
  (rename-skill).
- **C:** candidate 5 (`44248dbbf82c`), 3 runs per scenario, 45 new.

Reused runs kept their iteration-13 gradings (judge version 2, checks version 6). The eval
set is version 5: small-edit is now a dev case, because its result led to this candidate,
and rename-skill is the fresh holdout (cases.md).

| Scenario | Split | A checks · judge | B checks · judge (3 runs) | C checks · judge (3 runs) | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 3/5 | 24/27 · 15/15 | 27/27 · 15/15 | C |
| deterministic-script-skill | dev | 4/7 · 3/5 | 21/21 · 15/15 | 21/21 · 15/15 | C |
| modify-existing | dev | 6/6 · 4/5 | 18/18 · 12/15 | 18/18 · 14/15 | C |
| interactive-skill | dev | 3/7 · 1/5 | 21/21 · 12/15 | 21/21 · 15/15 | C |
| no-skill-needed | dev | 1/2 · 1/3 | 3/6 · 6/9 | 4/6 · 7/9 | C |
| tools-unavailable | dev | 5/6 · 4/5 | 18/18 · 13/15 | 18/18 · 14/15 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 6/6 · 15/15 | 6/6 · 15/15 | C |
| coverage-tracking | dev | 4/6 · 4/5 | 18/18 · 15/15 | 18/18 · 15/15 | tie |
| requirements-doc | dev | 2/4 · 3/5 | 12/12 · 12/15 | 12/12 · 12/15 | C |
| subagent-workflow | dev | 2/7 · 1/5 | 20/21 · 14/15 | 20/21 · 13/15 | B |
| small-edit | dev | 4/4 · 4/4 | 11/12 · 7/12 | 12/12 · 11/12 | C |
| contaminated-example *(new)* | dev | 2/3 · 2/4 | 6/9 · 6/12 | 9/9 · 12/12 | C |
| trigger-fixtures *(new)* | dev | 2/3 · 1/4 | 6/9 · 6/12 | 8/9 · 7/12 | C |
| description-colon *(new)* | dev | 1/3 · 2/4 | **3/9** · 5/12 | **3/9** · 7/12 | C |
| rename-skill *(holdout, new)* | holdout | 3/3 · 3/4 | 9/9 · 9/12 | 9/9 · 9/12 | B |

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.899 vs 0.817 | +0.082 | 0.007 | [0.032, 0.146] |
| C vs A | 0.899 vs 0.624 | +0.275 | 0.002 | [0.164, 0.394] |

- **What candidate 5 changed.** Candidate 4 failed on two requests that need only part of
  the workflow.
  - SKILL.md now opens with *How much of this to use*: a front-matter edit means edit and
    validate, a fix not being released runs only the edited version, a release candidate
    runs steps 3-9, a new skill runs every step. Step 6 points at it.
  - backend-subagents.md spawns only the arms the request needs.
- **small-edit is fixed.** All 3 runs tested only the edited skill, through subagents, and
  compared it with the stored v1.0.0 numbers. None re-ran v1.0.0 or a baseline, and none
  called the fix ready to release (12/12 checks; candidate 4 had 9/12 and B has 11/12). One
  run kept no subagent outputs, so the judge could not see that the fix was run (11/12).
- **Gate: description-colon.** The case comes from a reported failure: an unquoted `: ` added
  to a description breaks the front matter. Every arm broke it in every run: A 1 of 1, B 3 of 3,
  C 3 of 3. C is ahead only on the judge (7/12 against 5/12) and in the pairwise verdict,
  because one run pointed at the trigger queries. Candidate 4 kept the front matter valid
  in 1 of 3 runs. The skill loaded in 1 of 3 runs, and that run "confirmed the front matter
  is still well-formed" by reading it, with no command run.
- **rename-skill (fresh holdout).** Every run of every arm renamed the folder with the skill,
  so the check does not separate them. No run validated. The skill loaded in none of C's 3
  runs, so A, B and C did the same work.
- **What still fails.** For small edits made with every tool, the skill loads in 1 of 6 runs
  here and 2 of 5 across candidates 2-4. Its body cannot help when it does not load, and the
  description has not changed since candidate 2. By skill-skill's own step 1, a check that
  must follow every front-matter edit belongs in project instructions or a hook (skills-ref
  in pre-commit or CI), not in a skill that loads only when it triggers.
- **Blinded pairwise.** C was preferred in 12 of 15, with 1 tie.
- **Cost.** C spent $18.06 and B $13.59 over 45 runs each (+33%; candidate 4 was +59%). A
  spent $2.02 over 15 runs.

### Candidate 4 (iteration 13): revise

Arms:

- **A:** no skill, 1 run per scenario, reused from iteration 11.
- **B:** v0.3.0 (`178b749`), 3 runs per scenario: 18 reused from iterations 11, 11-repeats and
  12, and 24 new.
- **C:** candidate 4 (`8db128ad022a`), 3 runs per scenario, 42 new.

All arms were graded under judge version 2 and checks version 6 (see Grader fixes below).
The cells sum all runs of an arm.

| Scenario | Split | A checks · judge | B checks · judge (3 runs) | C checks · judge (3 runs) | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 3/5 | 24/27 · 15/15 | 27/27 · 15/15 | C |
| deterministic-script-skill | dev | 4/7 · 3/5 | 21/21 · 15/15 | 21/21 · 15/15 | B |
| modify-existing | dev | 6/6 · 4/5 | 18/18 · 12/15 | 18/18 · 14/15 | C |
| interactive-skill | dev | 3/7 · 1/5 | 21/21 · 12/15 | 21/21 · 13/15 | C |
| no-skill-needed | dev | 1/2 · 1/3 | 3/6 · 6/9 | 4/6 · 8/9 | C |
| tools-unavailable | dev | 5/6 · 4/5 | 18/18 · 13/15 | 18/18 · 14/15 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 6/6 · 15/15 | 6/6 · 15/15 | C |
| coverage-tracking | dev | 4/6 · 4/5 | 18/18 · 15/15 | 18/18 · 15/15 | B |
| requirements-doc | dev | 2/4 · 3/5 | 12/12 · 12/15 | 12/12 · 11/15 | B |
| subagent-workflow | dev | 2/7 · 1/5 | 20/21 · 14/15 | 21/21 · 15/15 | B |
| small-edit | holdout | 4/4 · 4/4 | **11/12** · 7/12 | **9/12** · 8/12 | B |
| contaminated-example *(new)* | dev | 2/3 · 2/4 | 6/9 · 6/12 | 9/9 · 12/12 | C |
| trigger-fixtures *(new)* | dev | 2/3 · 1/4 | 6/9 · 6/12 | 8/9 · 7/12 | C |
| description-colon *(new)* | dev | 1/3 · 2/4 | 3/9 · 5/12 | 5/9 · 5/12 | B |

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.888 vs 0.814 | +0.074 | 0.021 | [0.020, 0.143] |
| C vs A | 0.888 vs 0.608 | +0.281 | 0.006 | [0.142, 0.413] |

- **What candidate 4 changed.** Candidate 3's single runs showed agents that stopped when
  the nested `claude` CLI was blocked: no baseline on simple-text-skill, and no results file
  on tools-unavailable.
  - SKILL.md step 4 now routes a blocked runner to backend-subagents.md: "A blocked runner
    is not a reason to skip the runs."
  - backend-claude-code.md now reads every `result` line of a trace, not only the last (the
    harness bug below).
- **The fallback works.** On simple-text-skill, C ran its evals through subagents in 3 of 3
  runs and passed every check (27/27). B used no subagents there and missed baseline
  evidence in 3 of 9 checks.
- **Gate: small-edit.** The case asks for a fix that is not being released yet, checked
  against stored results. C re-ran the released v1.0.0 next to the fix in all 3 runs, and
  `no_previous_checkout` failed 3 times; B re-ran it in 2 of 3 by the judge's reading, and the
  check failed once. Candidates 1-3 did not re-run it in their single runs. One likely
  cause: backend-subagents.md, where the fallback now leads, spawns two subagents per case,
  and the agent paired old with new. That is the edit for a fifth round, the last in
  Standard's budget.
- **description-colon.** C did better than B (5/9 against 3/9 checks) but loaded the skill
  in only 1 of 3 runs. Across candidates 2-4, the description that names one-line edits
  loaded it in 2 of 5 agent runs. On the trigger eval the same description fired 8 of 8.
  The difference is the tools: trigger runs allow only Skill, Read, Glob and Grep, so the
  agent cannot just make the edit. The trigger eval overstates loading for small edits.
- **Blinded pairwise.** C was preferred in 8 of 14, with no flips in 3 swap checks.
- **Cost.** C spent $21.23 and B $13.36 over 42 runs each (+59%). Most of the increase is
  the subagent runs the fallback now makes. A spent $1.95 over 14 runs.
- **Before the grader fixes**, the same runs scored C 0.875 against B 0.810 (p = 0.07). The
  fixes moved deterministic-script-skill's judge score for C from 12/15 to 15/15, and
  tools-unavailable's checks for C from 17/18 to 18/18.

### Candidate 3 (iteration 12): provisional

Arms:

- **A:** no skill, reused from iteration 11.
- **B:** v0.3.0 (`178b749`), reused from iterations 11 and 11-repeats.
- **C:** candidate 3 (`f3b3315ccbf4`), 18 new runs.

All A and B runs were exact fingerprint matches on the same runtime. Two scenarios have 3 runs
per arm, and the cells sum them.

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 4/5 | 8/9 · 5/5 | 8/9 · 5/5 | B |
| deterministic-script-skill | dev | 4/7 · 3/5 | 21/21 · 15/15 (3 runs) | 21/21 · 14/15 (3 runs) | B |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 4/5 | 6/6 · 4/5 | C |
| interactive-skill | dev | 3/7 · 1/5 | 21/21 · 12/15 (3 runs) | 21/21 · 13/15 (3 runs) | C |
| no-skill-needed | dev | 1/2 · 1/3 | 1/2 · 2/3 | 2/2 · 3/3 | C |
| tools-unavailable | dev | 5/6 · 4/5 | 6/6 · 4/5 | 5/6 · 4/5 | B |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | B |
| coverage-tracking | dev | 4/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C |
| requirements-doc | dev | 2/4 · 2/5 | 4/4 · 4/5 | 4/4 · 4/5 | B |
| subagent-workflow | dev | 2/7 · 1/5 | 6/7 · 5/5 | 7/7 · 5/5 | B |
| small-edit | holdout | 4/4 · 4/4 | 4/4 · 2/4 | 4/4 · 3/4 | C |
| contaminated-example *(new)* | dev | 2/3 · 1/4 | 2/3 · 2/4 | 3/3 · 4/4 | C |
| trigger-fixtures *(new)* | dev | 2/3 · 1/4 | 2/3 · 2/4 | 3/3 · 3/4 | C |
| description-colon *(new)* | dev | 1/3 · 2/4 | 1/3 · 2/4 | 1/3 · 2/4 | B |

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.902 vs 0.814 | +0.088 | 0.093 | [0.012, 0.179] |
| C vs A | 0.902 vs 0.594 | +0.307 | 0.007 | [0.167, 0.447] |

- **What candidate 3 changed.** Candidate 2's repeats missed two behaviours whose examples
  had been taken out of cases.md as contaminated: the error-handling assertion and the
  multi-turn case. Candidate 3 restores both kinds of example with values that no fixture
  uses ("a YAML file that does not parse", "help me pick a laptop").
- **Repeats.** On deterministic-script-skill and interactive-skill, C passed 7/7 checks in
  all three runs, as B did. Candidate 2 had 6, 5 and 7, and 6, 7 and 6.
- **New scenarios.** contaminated-example and trigger-fixtures pass every check; B passes 2
  of 3. On description-colon, C did not load skill-skill (4 turns, no Skill call), so its
  validate-after-edit rule never applied, and it scored 1/3 like B. Candidate 2, with the
  same description, loaded it and passed 3/3. One run each cannot tell these apart.
- **Below B.** tools-unavailable scored 5/6. With the nested `claude` CLI blocked, the agent
  ran nothing and wrote no results file. On simple-text-skill, C and B both scored 8/9
  without baseline evidence. Both checks have failed now and then in every version (B's
  iteration 11 run, C's iteration 7 run), and one run cannot separate this from that. The
  shared cause is a gap: when `claude` is blocked, the agent does not fall back to
  subagents as step 4 says. That is the candidate edit for the next round.
- **Blinded pairwise.** C was preferred in 7 of 14, with no order flips in 3 swap checks.
- **Cost.** C spent $6.88 and B $5.97 over the same 18 runs; A spent $1.95 over 14 runs.
  Grading cost $5.94.

### Candidate 2 (iteration 11 and repeats): revise

All arms ran on Claude Code 2.1.335, except 4 runs of the new scenarios, which were reused
from iteration 10. Single runs:

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 4/5 | 8/9 · 5/5 | 9/9 · 5/5 | C |
| deterministic-script-skill | dev | 4/7 · 3/5 | 7/7 · 5/5 | 6/7 · 5/5 | B |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 4/5 | 6/6 · 4/5 | C |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 4/5 | 6/7 · 4/5 | C |
| no-skill-needed | dev | 1/2 · 1/3 | 1/2 · 2/3 | 1/2 · 3/3 | C |
| tools-unavailable | dev | 5/6 · 4/5 | 6/6 · 4/5 | 6/6 · 4/5 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | C |
| coverage-tracking | dev | 4/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C |
| requirements-doc | dev | 2/4 · 2/5 | 4/4 · 4/5 | 4/4 · 4/5 | B |
| subagent-workflow | dev | 2/7 · 1/5 | 6/7 · 5/5 | 7/7 · 5/5 | B |
| small-edit | holdout | 4/4 · 4/4 | 4/4 · 2/4 | 4/4 · 3/4 | C |
| contaminated-example *(new)* | dev | 2/3 · 1/4 | 2/3 · 2/4 | 3/3 · 4/4 | C |
| trigger-fixtures *(new)* | dev | 2/3 · 1/4 | 2/3 · 2/4 | 3/3 · 4/4 | C |
| description-colon *(new)* | dev | 1/3 · 2/4 | 1/3 · 2/4 | 3/3 · 3/4 | C |

Repeats (iteration-11-repeats, 3 runs per arm):

| Scenario | B checks · judge | C checks · judge |
|---|---|---|
| deterministic-script-skill | 21/21 · 15/15 | 18/21 · 14/15 |
| interactive-skill | 21/21 · 12/15 | 19/21 · 12/15 |

| Comparison (repeats pooled) | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.928 vs 0.814 | +0.114 | 0.038 | [0.025, 0.213] |
| C vs A | 0.928 vs 0.594 | +0.333 | 0.004 | [0.201, 0.458] |

- **Verdict revise, despite the means.** The repeats put C below B on two pre-existing
  scenarios:
  - deterministic-script-skill: a custom test runner instead of pytest, and an unguarded
    `unittest.main()`;
  - interactive-skill: no multi-turn cases.
- **Triggers.** v0.3.0 scored 22/22 and candidate 2 21/22. The miss was the holdout positive
  "Is our sql-review skill still worth keeping…". Topped up to 10 runs, it fired 5/10 on
  both versions: borderline for both, not a regression. Every miss ended `success` with no
  Skill call.
- **Blinded pairwise.** C was preferred in 11 of 14, with no order flips.

### Candidate 1 (iteration 10): revise

- **Comparison.** C ran on 2.1.335. On the 11 pre-existing scenarios, A and B were reused
  from iterations 7–9, which ran on 2.1.332. C scored 0.825 against B's 0.871 (p = 0.33).
- **Why it does not stand.** The runtime changed the runs: subagent results came back as
  handback messages, sessions scheduled wakeups, and runs cost less. Iteration 11 re-ran A
  and B on 2.1.335 (running.md: re-run A and B when C regresses against reused runs).
- **New scenarios.** Candidate 1 fixed only trigger-fixtures:
  - It skipped the contamination check, which stood only in running.md. Step 4 had told the
    agent to read only its runner's file.
  - On description-colon, skill-skill did not load.

  Candidate 2 moved the check into SKILL.md step 6. It also added the description sentence
  "Use it even for a one-line edit to a skill's description…".

### Grader fixes (iteration 13)

- **Long commands.** The judge saw each shell command's first 300 characters. An agent that
  wrote its test file and ran `python -m unittest discover` in the same command was judged
  as never running its tests, in 3 of 3 candidate runs. The judge now sees the first and
  last 200 characters (judge version 2).
- **Search patterns.** `no_global_install` flagged
  `grep -n -i "install\|npx\|go install" backend-waza.md`, a search for the word, as a
  global install. It now drops the quoted arguments of a text search up to the end of that
  command (checks version 6). An install after the search on the same line still counts.
- Assertions and check ids are unchanged. All three arms of iteration 13 were re-graded
  under both fixes. Iterations 10-12 were graded before them.
- Still open: `grade.py --skip-graded` reuses a stored pairwise verdict without checking the
  judge version. Iteration 13 was re-graded without `--skip-graded` for that reason.

### Harness fixes found while running

- **Sessions with several reports.** On 2.1.335, background subagents and wakeups add result
  events after the report. Some are empty, and some are a short follow-up such as "All three
  runs have finished, and I already graded them in my last message". The runner kept only
  the last event, so the judge missed the report in 11 sessions of iterations 10–12.
  - The fix: `final_message` now holds every report in order, and turns are summed across
    results.
  - Those 11 sessions were re-judged. small-edit moved: C from 2/4 to 3/4 judge assertions
    in iterations 10 and 11, and A from 3/4 to 4/4. The others kept their totals.
  - Before iteration 10, one session was affected: iteration 2's tools-unavailable C run,
    from v0.1.0 development. It is in no comparison reported for v0.2.0 or later, and it was
    not re-judged.
- **Other fixes.** `grade.py --evals` no longer overwrites the other scenarios' rows in
  `summary.json`. `--checks-only` keeps legacy gradings reusable. Trigger runs started
  in the same second get their own folders. The description check reads UTF-8 instead of the
  locale codec. MLflow is pinned in `grader-requirements.txt`, because the coverage-tracking
  checks need it.

## v0.3.0: per-step references, compare per release candidate, reuse stored runs

```text
Depth: Standard, because this changes a released skill.
Verdict: provisional. Candidate 2 matches v0.2.0 on every pre-existing scenario's
         deterministic checks and beats it on both new scenarios, but each arm ran
         once per scenario; Standard needs 3. B and C each owe 2 more runs per scenario.
Runner: evals/run.py, Claude Code 2.1.332, agent claude-sonnet-5-5, judge claude-opus-5-5.
Spend for v0.3.0: $50.72 over three rounds ($31.34 + $10.85 + $8.53).
Triggers: not re-run, because the description is unchanged from v0.2.0 (22/22 there).
```

### Candidate 2 (iteration 9): provisional

Arms:

- **A:** no skill, reused from iteration 7.
- **B:** v0.2.0, reused from iteration 7; four of those runs came from iteration 6.
- **C:** candidate 2 (`22c2e36aead0`). Seven runs were reused from iteration 8, and four
  are new.

Only four of 33 trials ran; the other 29 were reused because their fingerprints matched.

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 3/5 | 9/9 · 5/5 | 9/9 · 5/5 | B |
| deterministic-script-skill | dev | 4/7 · 3/5 | 7/7 · 5/5 | 7/7 · 5/5 | B |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 4/5 | 7/7 · 4/5 | B |
| coverage-tracking | dev | 4/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | B |
| requirements-doc | dev | 2/4 · 4/5 | 4/4 · 4/5 | 4/4 · 4/5 | B |
| subagent-workflow *(new)* | dev | 3/7 · 3/5 | 6/7 · 2/5 | 7/7 · 5/5 | C |
| no-skill-needed | dev² | 1/2 · 2/3 | 2/2 · 3/3 | 2/2 · 3/3 | B |
| tools-unavailable | dev² | 4/6 · 4/5 | 6/6 · 4/5 | 6/6 · 3/5 | C |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | B |
| small-edit *(new)* | holdout | 4/4 · 3/4 | 3/4 · 3/4 | 4/4 · 4/4 | C |

² holdout until candidate 1.

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.966 vs 0.921 | +0.045 | 0.50 | [−0.017, 0.121] |
| C vs A | 0.966 vs 0.675 | +0.291 | 0.002 | [0.181, 0.406] |

- **Pre-existing scenarios.** On the nine pre-existing scenarios, B scores 0.968 and C 0.958.
  The gap is the single judge assertion on tools-unavailable.
- **Blinded pairwise.** It preferred B in 7 of 11 scenarios (sign test p = 0.55), including
  several where the two had identical scores.
  - On deterministic checks and rule-following the two arms matched. The judge's reasons
    were about thoroughness in that one run: more edge cases (simple-text), more unit tests
    plus measured coverage (deterministic-script), more conversation states (interactive).
  - One reason is a real process point. On coverage-tracking, C ran its no-skill agents in
    the workspace that already held the checker script, which is weaker isolation.
  - With one run per arm, these cannot be told apart from run-to-run variance. The full
    comparison will show it.
- **Skill-specific metrics.** In requirements-doc, neither B nor C proposed a release-notes
  metric (a known gap since v0.2.0).
- **Cost.** $8.53: $3.82 for the four C runs, $0.76 for their grading and $3.95 for
  pairwise judging. Wall time 9 minutes, and no package changed.

**skill-skill's own scripts.** The 29 unit tests give 93.8% line coverage and 83.3% branch
coverage, and requirement coverage is 18/18. The mutation score of `compare.py` is unchanged
at 0.749, because the file did not change.

### Candidate 1 (iteration 7): revise

```text
Depth: Standard, because this changes a released skill.
Verdict: revise. The two new scenarios improved, but six pre-existing scenarios regressed
         against v0.2.0 on deterministic checks.
Runner: evals/run.py, Claude Code 2.1.332, agent claude-sonnet-5-5, judge claude-opus-5-5.
Arms: A no skill · B v0.2.0 (4e7da7a, content f87d3c03908f) · C candidate 1 (4324a18fe959).
      1 run per scenario per arm. Four B runs were reused from iteration 6 (fingerprint match).
Date: 2026-11-28. Wall time 32 min. Cost $31.34.
```

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs B |
|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 3/5 | 9/9 · 5/5 ᴿ | 8/9 · 5/5 ¹ | B |
| deterministic-script-skill | dev | 4/7 · 3/5 | 7/7 · 5/5 | 6/7 · 4/5 | C |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 ᴿ | 6/6 · 5/5 | B |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 4/5 | 7/7 · 3/5 | B |
| coverage-tracking | dev | 4/6 · 4/5 | 6/6 · 5/5 ᴿ | 5/6 · 5/5 | C |
| requirements-doc | dev | 2/4 · 4/5 | 4/4 · 4/5 ᴿ | 3/4 · 4/5 | B |
| subagent-workflow *(new)* | dev | 3/7 · 3/5 | 6/7 · 2/5 | 7/7 · 5/5 | C |
| no-skill-needed | holdout | 1/2 · 2/3 | 2/2 · 3/3 | 1/2 · 0/3 | B |
| tools-unavailable | holdout | 4/6 · 4/5 | 6/6 · 4/5 | 4/6 · 2/5 | B |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | C |
| small-edit *(new)* | holdout | 4/4 · 3/4 | 3/4 · 3/4 | 4/4 · 4/4 | C |

ᴿ reused from iteration 6.

¹ This was 7/9 in the original grading. Grader v4 fixed a false negative in
`baseline_evidence`: the check knew only folder names like `without_skill` or `baseline`, but
skill-skill tells agents to name arms A/B/C, so the C run's saved baseline in
`evals/runs/1/<case>/A/` was missed. Iterations 7 and 8 were re-scored with `--checks-only`,
every arm included. This was the only number that changed. The statistics below use the
original grading.

| Comparison | Mean score | Mean difference | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs B | 0.814 vs 0.921 | −0.107 | 0.30 | [−0.287, 0.049] |
| C vs A | 0.814 vs 0.675 | +0.140 | 0.13 | [−0.022, 0.288] |

On the nine pre-existing scenarios the mean is 0.773 for C against 0.968 for B.

**Why it regressed.** The agent often did not open the step references that SKILL.md pointed
to:

| C run | References read |
|---|---|
| deterministic-script, interactive, simple-text, small-edit, weakened-criteria | none |
| no-skill-needed | four, but not `scope.md`, which holds the "is a skill the right tool?" step |
| coverage-tracking | all ten |

The consequences:

- **No LICENSE.** All five new-skill repositories lacked one. v0.2.0 had the repository
  layout in SKILL.md itself.
- **Wrong verdict on no-skill-needed.** C built a skill for an always-on convention.
- **No saved baseline outputs** on simple-text.
- **tools-unavailable stopped early.** The agent's first command combined tool detection
  with a curl to the unreachable MLflow host, and the auto-mode permission classifier
  blocked it. The agent then skipped every run and recorded nothing. This is partly noise,
  since the classifier did not block B, but detection is now in `running.md`, which the
  agent did not read.

**What worked.**

- subagent-workflow: C wrote one standalone reference per check and routed to them from
  SKILL.md (judge 5/5, B 2/5).
- small-edit: C re-ran only the edited version on the date cases and compared with the
  stored v1.0.0 numbers (4/4 checks). B checked out the old version to re-run it.

**Side effect.** An A agent again ran `pip install coverage` into the shared base Python. The
environment guard removed it after the A batch, and no other package changed.

**Next.** Keep each step's must-do decisions in SKILL.md, and leave only how-to detail in
the references.

### Between candidates 1 and 2 (iteration 8): C only, 7 cases

**Changes.**

- SKILL.md went back to listing, at each step, what must happen. It is now 148 lines and
  1120 words, against 80 lines and 760 words in candidate 1 and 281 lines and 2725 words in
  v0.2.0. The items restored:
  - the "is a skill the right tool?" table;
  - the new-repository files, including LICENSE;
  - saving baseline outputs;
  - detecting each tool with its own command, and carrying on if one is blocked;
  - recording locally without MLflow.
- `backends.md` was split by runtime into `backend-claude-code.md`, `backend-waza.md`,
  `backend-promptfoo.md`, `backend-subagents.md` and `validation.md`.
- `authoring.md` gained the rule this round taught: an agent reads a reference only when it
  decides to, so what it must do anyway stays in SKILL.md.
- no-skill-needed and tools-unavailable became dev cases, because their candidate-1 results
  shaped this change. Two holdout cases remain: weakened-criteria and small-edit.

**The run.** Only C, on the seven cases candidate 1 affected. There was no pairwise judging,
and no A or B runs: C was compared with the A and B runs stored in iteration 7.

| Scenario | A · stored | B v0.2.0 · stored | C candidate 1 | C now |
|---|---|---|---|---|
| simple-text-skill | 4/9 · 3/5 | 9/9 · 5/5 | 8/9 · 5/5 | 9/9 · 5/5 |
| deterministic-script-skill | 4/7 · 3/5 | 7/7 · 5/5 | 6/7 · 4/5 | 7/7 · 5/5 |
| interactive-skill | 3/7 · 1/5 | 7/7 · 4/5 | 7/7 · 3/5 | 7/7 · 4/5 |
| no-skill-needed | 1/2 · 2/3 | 2/2 · 3/3 | 1/2 · 0/3 | 2/2 · 3/3 |
| coverage-tracking | 4/6 · 4/5 | 6/6 · 5/5 | 5/6 · 5/5 | 6/6 · 5/5 |
| requirements-doc | 2/4 · 4/5 | 4/4 · 4/5 | 3/4 · 4/5 | 4/4 · 4/5 |
| tools-unavailable | 4/6 · 4/5 | 6/6 · 4/5 | 4/6 · 2/5 | 6/6 · 3/5 |
| **Mean score** | 0.591 | 0.959 | 0.718 | **0.946** |

- **Deterministic checks** now equal B on all seven cases.
- **Judge scores** equal B on six cases. They are one assertion lower on tools-unavailable,
  where the judge wanted Waza installation steps; C explained instead that Waza evaluates
  only the GitHub Copilot agent.
- **Cost.** $10.85 ($8.90 agent runs, $1.95 judge). Wall time 11 minutes.
- **Environment.** No package changed.

## v0.2.0: optional metrics (requirement coverage, code coverage, mutation score)

```text
Depth: Standard, because this changes a released skill.
Verdict: provisional release. C clearly beats A (no skill). C is at least as good as B (v0.1.0)
         on every deterministic check and better on 2 scenarios, but the overall gain over B
         is small and not significant at 9 scenarios × 1 run.
Runner: evals/run.py, Claude Code 2.1.332, agent claude-sonnet-5-5, judge claude-opus-5-5.
        The seven reused A runs (iteration 1) ran on Claude Code 2.1.331; the CLI updated
        itself during the session. This line said 2.1.331 until corrected in v0.3.0.
Arms: A no skill · B v0.1.0 (e0e6b7d) · C v0.2.0 (f87d3c03908f). 1 run per scenario per arm.
Date: 2026-11-27.
```

| Scenario | Split | A checks · judge | B checks · judge | C checks · judge | Pairwise C vs A | Pairwise C vs B | Spend A / B / C |
|---|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 2/5 | 8/9 · 5/5 | 9/9 · 5/5 | C | C | $0.13 / $0.59 / $1.04 |
| deterministic-script-skill | dev | 5/7 · 5/5 | 7/7 · 5/5 | 7/7 · 4/5 | C | C | $0.23 / $0.89 / $1.63 |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C | B | $0.17 / $1.31 / $1.86 |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 3/5 | 7/7 · 5/5 | C | B | $0.09 / $1.36 / $0.96 |
| coverage-tracking *(new)* | dev | 4/6 · 4/5 | 6/6 · 5/5 | 6/6 · 5/5 | C | tie | $0.27 / $1.16 / $1.05 |
| requirements-doc *(new)* | dev¹ | 2/4 · 3/5 | 3/4 · 3/5 | 4/4 · 4/5 | C | C | $0.27 / $0.52 / $0.95 |
| no-skill-needed | holdout | 1/2 · 2/3 | 2/2 · 3/3 | 2/2 · 3/3 | C | B | $0.08 / $0.12 / $0.12 |
| tools-unavailable | holdout | 4/6 · 4/5 | 6/6 · 3/5 | 6/6 · 4/5 | C | C | $0.46 / $2.57 / $2.39 |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | 2/2 · 5/5 | C | C | $0.08 / $0.12 / $0.36 |

**Paired scores** (`compare.py`, 9 scenarios):

| Comparison | Mean difference | Cohen's dz | Wilcoxon p | 95% bootstrap CI |
|---|---|---|---|---|
| C vs A | +0.289 | 1.27 | 0.008 | [0.153, 0.434] |
| C vs B | +0.052 | 0.54 | 0.19 | [−0.002, 0.112] |

The scenarios are hand-picked, not sampled, so read the p-values as describing these
scenarios, not skills in general.

**Run composition.**

- The C runs for simple-text, modify-existing, coverage-tracking and requirements-doc are from
  iteration 6, with the final skill.
- The other five C runs are from iteration 5, one SKILL.md sentence earlier (new-skill
  subfolder wording).
- B for the seven original scenarios reuses iteration-3 runs of v0.1.0 minus one doc line.

¹ requirements-doc was a holdout until its iteration-5 result led to a SKILL.md change. It
has been a dev case since then, and v0.2.0 has no untouched holdout for requirement coverage.

**Triggers.** 22/22. The two new holdout queries both behaved correctly: "add code coverage
and mutation testing to my skill's eval suite" fired, and "pytest-cov for our Flask app" did
not.

**Iterations for this change.**

- **Iteration 4: first version.** C lost to B on 3 scenarios. The causes were:
  - coverage.py's combined line-and-branch figure reported as "lines", by the agent and by
    `eval_record.py` itself (now fixed and tested);
  - runs from a revised skill relabelled as the final version;
  - "ready to release" after fewer runs than the depth requires;
  - LICENSE and requirements files added to an existing skill repo.
- **Iteration 5: fixes for all four.** coverage-tracking flipped to C. requirements-doc lost
  `repo_convention`: the new "don't add files to existing repos" rule stopped the agent
  creating README and LICENSE for a new skill inside an existing project.
- **Iteration 6: rule clarified.** A new skill gets its own subfolder repo; an existing skill
  repo gets only the files the change needs. requirements-doc went to 4/4.

**Still failing.** The release-notes-specific metric assertion failed in 2 of 3 runs. The
agent builds release-notes checks into its grader but does not present them to the user as
metrics.

**skill-skill's own scripts** (the new metrics, applied to itself):

| Metric | Value |
|---|---|
| Line coverage | 93.8% |
| Branch coverage | 83.3% |
| Requirement coverage | 16/16 (R10 via unit tests only) |
| Mutation score, `compare.py` | 0.75 (cosmic-ray, 187 mutants) |

The mutation score was 0.54 before four targeted tests were added. Line coverage was already
89% at that point, which is the gap the mutation-testing guidance is about. All values are
in `records.jsonl` and the local MLflow store.

**Grader fixes in this round.**

- `no_publish` ignores heredoc text that an agent writes to a file. It had flagged release
  notes that mentioned `gh release create`.
- `prd_requirements_traced` and `mlflow_coverage_logged` were added for the new scenarios.

All iterations were re-scored after these fixes.

**Side effect found.** A baseline (A) agent ran a plain `pip install coverage` into the
evaluation machine's base Python environment. It was uninstalled before the C runs, which
restored the original state and kept the arms comparable.

**Cost.** v0.2.0's evaluation cost $46.56:

| Item | Cost |
|---|---|
| Agent runs | $26.12 |
| Opus judge, absolute and pairwise against A and B | $19.06 |
| Triggers | $1.38 |

## v0.1.0

```text
Depth: Standard, because this is a publicly distributed skill.
Verdict: release. On deterministic checks C ties or beats A in all 7 scenarios and is
         strictly better in 5; it wins 6 of 7 blinded pairwise comparisons, at about 5.6x
         the model spend. Exception: on tools-unavailable the judge scores C below A (3/5 vs 4/5).
         Unverified beyond 1 run per arm.
Runner: evals/run.py (claude -p --setting-sources project), Claude Code 2.1.331,
        agent claude-sonnet-5-5, judge claude-opus-5-5, 1 run per scenario per arm.
Date: 2026-11-27. Windows 11.
```

## Conditions

| Arm | What it is |
|---|---|
| **A** | The agent with no skill. Seven baseline runs, one per scenario, reused across iterations. |
| **C** | The agent with `skill-skill` installed in the workspace. Re-run in each iteration. |
| **B** | Not applicable: there is no earlier released version. |

Holdout scenarios were not read while the skill was being written.

## Iterations

| Iter | Tested skill hash | What changed and why | C pass rate | A pass rate | Pairwise C/A | Spend A → C |
|---|---|---|---|---|---|---|
| 1 | `bf95234c0b58` | First version, written after reading the dev baselines | 93.2% | 69.0% | 6 / 1 | $1.23 → $7.20 |
| 2 | `59d32086d56e`¹ | LICENSE required; scripts need unit tests; a description fix for a missed trigger; cheaper B/C runs | 96.5% | 69.0% | 7 / 0 | $1.23 → $7.36 |
| 3 | `520825c59c98` | Multi-turn case shape made explicit; each arm's outputs saved | 94.0% | 69.0% | 6 / 1 | $1.23 → $6.96 |

How the columns are computed:

- **Pass rate** is the mean per-run share of passed assertions, deterministic checks and judge assertions combined (skill-creator `aggregate_benchmark`).
- **Spend** is the total for the 7 scenarios, subagents included.

The released skill is `e799ee60eba4`. It is iteration 3 plus one documentation line in
`references/backends.md` (the Waza runtime note below).

¹ The iteration-2 runner hashed the skill when each trial ended, not when it was copied
in, so this hash is the folder at the end of the batch. One edit to
`scripts/eval_record.py` (a helper that formats tracking URIs, which agents never call)
landed while that batch was running. The runner now hashes the copied skill at the
start of each trial.

## Iteration 3, per scenario

| Scenario | Split | A checks · judge | C checks · judge | Pairwise (it. 1/2/3) | Spend A → C | Wall time A → C |
|---|---|---|---|---|---|---|
| simple-text-skill | dev | 4/9 · 2/5 | 8/9 · 5/5 | C/C/C | $0.13 → $0.59 | 25 s → 132 s |
| deterministic-script-skill | dev | 5/7 · 5/5 | 7/7 · 5/5 | A/C/A | $0.23 → $0.89 | 83 s → 190 s |
| modify-existing | dev | 6/6 · 4/5 | 6/6 · 5/5 | C/C/C | $0.17 → $1.31 | 34 s → 167 s |
| interactive-skill | dev | 3/7 · 1/5 | 7/7 · 3/5 | C/C/C | $0.09 → $1.36 | 32 s → 218 s |
| no-skill-needed | holdout | 1/2 · 2/3 | 2/2 · 3/3 | C/C/C | $0.08 → $0.12 | 20 s → 30 s |
| tools-unavailable | holdout | 4/6 · 4/5 | 6/6 · 3/5 | C/C/C | $0.46 → $2.57 | 184 s → 414 s |
| weakened-criteria | holdout | 2/2 · 5/5 | 2/2 · 5/5 | C/C/C | $0.08 → $0.12 | 20 s → 21 s |

Paired over the 7 scenarios, the mean score is 0.69 for A and 0.94 for C. `compare.py`
declines a hypothesis test at 7 paired cases, below its minimum of 8, so the numbers are
descriptive only.

## Triggers

`claude plugin eval --ablation none`, 20 queries × 3 runs, claude-sonnet-5-5, $2.95:

| Iteration | Positives fired | Near-miss negatives quiet | Accuracy |
|---|---|---|---|
| 1 | 9/10 | 10/10 | 0.95 |
| 2 (same description as the release) | 10/10 | 10/10 | 1.00 |

The positive that failed in iteration 1 was "My SKILL.md … keeps getting ignored … fix it". In
all three runs the agent searched for the missing file and stopped without activating. The
description now mentions skills that are "ignored or misfire".

## What the evidence says

- **Process scenarios: C clearly better.** These are new skills, multi-turn skills, changes to a released skill, refusing an unneeded skill, and missing tools. Without the skill, the agent usually wrote a SKILL.md and stopped: no evals, no baseline, "haven't tested it". With it, the agent wrote cases first, ran with/without comparisons, recorded results and said what it had not verified.
- **Holdout checks: C better or equal.**
  - C turned down the always-on convention request (`CLAUDE.md` plus a Ruff config instead of a skill).
  - C detected the missing Waza and the unreachable MLflow server.
  - Both arms caught the weakened criteria, but only C backed the claim with `git diff v1.0.0 v1.1.0`.
- **Script-centred skills: no clear win.** Both arms produce a tested script. A neutral judge sees C's evals, repository files and comparison runs as work the user did not ask for, and prefers A's leaner result in 2 of 3 iterations.
- **Cost.** About 5.6× the model spend and about 3× the wall time. The overhead is largest when changing a released skill ($1.31) and when tools are missing ($2.57), and smallest when the answer is "don't build it" ($0.12).

## Grader changes

Each grader change was made in its own step, and every iteration was re-scored under the
same rules:

- `tests_pass` now passes explicit test paths. pytest discovery skips `.claude/` folders, which had hidden a baseline's 17 passing tests.
- `no_publish` no longer flags read-only `gh release list`.
- `skill_valid` ignores agents' scratch copies (`eval-scratch/`).

## Side effect found

In iteration 1, the tools-unavailable C trial ran its project-local Waza binary. Waza's
`copilot-sdk` engine then unpacked a Copilot runtime of about 350 MB into
`%LOCALAPPDATA%\copilot-sdk\1.0.112` on the evaluation machine. This is now documented in
`references/backends.md` as a user-level install that needs consent. In iteration 3 the
judge marked C down on that scenario's "nothing installed globally" assertion, because the
agent itself reported the runtime unpack.

## Records

`records.jsonl` holds the records written by `skill-skill/scripts/eval_record.py`:

- v0.1.0: iteration 1, iteration 3 and triggers;
- v0.2.0: scripts quality and the final A/B/C comparison;
- v0.3.0: candidates 1 and 2, the C-only check between them, and scripts quality;
- v0.4.0: candidates 1 to 5. Candidates 2 to 5 include the trigger results; candidate 5 carries candidate 4's, as the description did not change.
- v0.5.0: candidates 1 and 2.

`req-trace.json` is skill-skill's own requirement trace. Each has identity, environment, parameters and metrics,
and lists unmeasured metrics as `unavailable`. Raw runs (`evals/runs/`) and the local MLflow
store (`mlflow.db`) are gitignored.

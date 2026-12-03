# Step 7: grade the runs

**Input:** each run's raw outputs and its case's assertions. **Output:** per-run results in
the Agent Skills `grading.json` shape: `assertion_results` entries with text, passed and
evidence, plus a `summary`.

## Cheapest reliable check first

1. deterministic assertions and structure checks;
2. execution: run the code, the tests, the produced script;
3. semantic similarity, as a diagnostic only, never as proof of correctness;
4. an LLM judge with an explicit rubric (below);
5. human review, for subjective or ambiguous cases.

- **Coding skills.** Compile, run and test the output. Never score proxies such as comment
  density.
  - Run it in a scratch copy of the outputs, with the grader's own environment. A venv
    the agent created stops working once its folder moves, because its scripts' `#!`
    lines name the old path. Using it misgraded a passing run.
- **Coverage and mutation score.** They show how strong the tests of bundled scripts are,
  not whether the code is correct. A file can show 89% line coverage while its tests miss
  half of its injected bugs.
- **Checks that could not run** are `unavailable`, never a pass or a fail.

## LLM judges

- **Rubric.** The judge's rubric is the assertions. It must quote evidence for every PASS,
  and an output that only claims success does not count.
- **Cited files.** Check in code that every file a verdict cites exists in the outputs. A
  verdict that cites a missing file does not count; judge it again.
- **Noise.** The same unchanged output scored 3/5, 3/5 and 0/5 in three rounds. Judge each
  decisive assertion twice: one whose verdict decides the gate or a comparison. If the two
  verdicts differ, the assertion is unresolved: settle it with a check in code or a human.
- **Independence.** The judge works in a separate context. It sees the task, the outputs
  and the rubric, never the skill text or which arm produced what.
- **Blinding.** Label the arms X and Y in random order, and strip the skill's name from the
  outputs.
- **Pairwise.** Pairwise preference ("X, Y or tie") is for a release candidate, against
  the last release.
  - Check for position bias: judge 3 cases (all of them, if fewer) a second time with X
    and Y swapped. A verdict that flips with the order counts as a tie.
  - A pairwise verdict cannot be reused once either output changes. Per-run scores can be.
- **Research depth.** Calibrate the judge against 5–10 human-labelled outputs before
  trusting it.

## Regression types

| Type | Question | Detect with |
|---|---|---|
| Skill | Does the agent still behave as specified? | B and C on the same cases |
| Artifact | Is the produced code or document worse? | Execution, deterministic checks, blinded judge |
| Trigger | Does it fire when it should, and only then? | Trigger queries, runs as in [running.md](running.md) |
| Integration | Does it collide with other installed skills? | The collection checks in [cases.md](cases.md) |

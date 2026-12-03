# Step 9: gate, release, maintain

**Input:** the release candidate's comparison, judged against criteria fixed before the
results were seen. **Output:** a verdict, the README's evaluation summary, and the final
report in the format given in SKILL.md.

## Gate

Recommend release only if all of these hold:

- critical requirements and required deterministic tests pass;
- there is no unacceptable regression against B;
- C beats A by a margin that matters, or does something A cannot;
- positive triggers fire and negatives do not;
- the user's constraints hold;
- dependencies and permissions are documented;
- results are traceable to a commit.

Two verdicts cap what you can claim:

- **Provisional.** If fewer runs were made than the depth requires, the verdict is at most
  provisional. The report says which runs are still owed.
- **Unverified.** If the evaluation could not run, the verdict is unverified. The report
  lists exactly what was not run.

**Cost.** Judge cost by the total cost of the task: model spend, time, retries, human
corrections and failure risk, not tokens alone. A skill that spends more tokens but removes
rework can win.

## Iterating

When a candidate fails, read the transcripts and edit the skill. Check each edit the way
running.md describes for edits between candidates, then make a new candidate. The budget is
Quick 2 rounds and Standard 3–5. After that, report what still fails. If the owner approves
more rounds, each extra round is a deviation from the depth: tag its record
(`--tag deviation="round 3 of a Quick budget of 2, approved by the owner"`), and name the
deviation in the final report's Depth line.

## Changing criteria

Criteria are frozen once a baseline has run. Legitimate reasons to change them are a new
requirement, an assertion that was wrong, or a flaky grader. In that case:

1. Change the criteria in their own commit, with the reason.
2. Re-grade, or re-run, the previous version under the new criteria.
3. Compare like with like. A pass rate measured on a different eval set is not a
   comparison.

## Release

- **README.** Cover:
  - what the skill does;
  - how to install it (`npx skills add <owner>/<repo>`, or copy the skill folder into the
    agent's skills directory);
  - a usage example;
  - supported agents;
  - dependencies and permissions;
  - known limitations;
  - an evaluation summary: model, date, case count, runs, and the A/B/C results.
- **Publishing.** Push, tag, publish or release only with the user's explicit go-ahead.

## Maintain

- **Keep the release's runs.** Keep its raw runs with their fingerprints, gitignored, so
  the next release can reuse them.
- **Real-world failures.** Turn each one into a case that fails on the current version
  before you fix it (see [cases.md](cases.md)).
- **Model upgrade.** Re-run A and B against C. If A has caught up, simplify the skill or
  deprecate it.
- **Runtime upgrade.** Re-run, or reuse the stored runs, as the user chooses (see
  running.md).

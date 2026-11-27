# Designing skill evaluations

## Contents

- Case format
- Writing assertions
- Coverage checklist
- Dev and holdout splits
- Multi-turn (interactive) skills
- Skill collections and integration
- LLM judges
- Regression types
- Changing criteria
- Turning a reported failure into a regression case

## Case format

`evals/evals.json` follows the Agent Skills format (agentskills.io, "Evaluating skills").
`split` is this skill's addition, and `files` are paths relative to the repo root:

```json
{
  "skill_name": "meeting-notes",
  "evals": [
    {
      "id": "relative-dates",
      "split": "dev",
      "prompt": "Summarize this standup (meeting date 2026-03-02): Priya ships the login fix by Friday...",
      "files": [],
      "expected_output": "Action items with owners and ISO due dates.",
      "assertions": [
        "every action item names exactly one owner taken from the transcript",
        "'by Friday' is converted to 2026-03-06"
      ]
    }
  ]
}
```

`evals/trigger_queries.json` holds `[{"query": "...", "should_trigger": true, "split": "dev"}]`.

## Writing assertions

- **Observable.** An assertion names something visible in the output or in the workspace.
- **Pass/fail.** It has a definite outcome.
- **Specific.** It is tied to the requirement it checks.

| Weak | Strong |
|---|---|
| "The summary is good" | "Lists all three action items from the call" |
| "Handles errors" | "On a CSV with an unknown header, exits non-zero and writes no output file" |
| "Follows the format" | "First line matches `^(feat\|fix\|docs)(\(.+\))?!?: .{1,72}$`" |
| "Asks good questions" | "Never asks for information the user already gave" |

Push every assertion that code can check into code: regex, file existence, JSON schema,
running the tests. Keep rubric assertions for judgement calls. Graders must quote evidence
for a PASS, and an output that merely claims success does not count.

## Coverage checklist

- Normal use, at the level of detail a real user gives.
- Edge cases: empty, huge or unusual input, and conflicting requirements.
- Invalid or incomplete input. The skill should ask, refuse or flag it, not invent.
- Explicit user constraints, such as "no network" or "keep it under 200 words".
- Known failure modes, from the baseline run and from bug reports.
- Negative activation: near-miss prompts that share keywords but need something else.
- Multi-turn and integration cases, when the skill is interactive or ships with siblings.

## Dev and holdout splits

Iterate on `dev` cases only. Look at `holdout` results once, before release. If you change
the skill because of a holdout failure, that case is now a dev case, so add fresh holdout
cases. Size: about two dev cases for every holdout case.

## Multi-turn (interactive) skills

- **Profiles.** Write fixed, reusable simulated-user profiles, e.g. `evals/profiles/terse-traveller.md`. Each holds:
  - the facts the user knows;
  - which facts they volunteer, and which they give only when asked;
  - their answer style, such as terse, chatty, or changes their mind once;
  - when they would give up.
- **Simulator.** Drive each conversation with a simulator agent that sees only the profile, never the skill. Cap the turns.
- **Backends.** Waza: `inputs.responder` and `follow_up_prompts`. `claude plugin eval`: `context.history_file` replays a transcript and grades the next turn. Elsewhere: a subagent playing the profile.
- **Metrics:**
  - completeness: the required facts collected before the output was produced;
  - redundant questions: asking for something already given;
  - unnecessary questions: asking for something the output does not use;
  - contradictions and unstated assumptions;
  - turns to completion;
  - whether it stopped asking once it had enough.
- **Interventions.** Separate natural confirmations, the ones a careful human assistant would also ask, from avoidable interventions.

## Skill collections and integration

Install all of the collection's skills, plus any commonly co-installed skills, then check:

- **Activation conflicts.** Each trigger query should fire exactly the intended skill. Record which skill actually fired.
- **Duplicated responsibility.** Two descriptions claiming the same requests. Merge them, or sharpen the boundaries in both.
- **Instruction conflicts.** Read the bodies side by side for contradictory rules: formats, file locations, tool policies.
- **Context cost.** Tokens per task with the whole collection installed against just the needed skill.
- **Cooperation.** For skills meant to hand off to each other, one end-to-end case per handoff.

## LLM judges

- **Rubric.** Give the judge an explicit rubric (the assertions) and require quoted evidence for each PASS.
- **Context.** Use an independent context. The judge sees the task, the outputs and the rubric, and never the skill text or which arm produced what.
- **Blinding.** Label arms X/Y in random order, and strip the skill's name from the outputs.
- **Pairwise.** Pairwise preference ("X, Y or tie") complements per-assertion grading. Check for position bias by swapping the order on a few cases.
- **Research depth.** Calibrate the judge against 5–10 human-labelled outputs before trusting it.

## Regression types

| Type | Question | Detect with |
|---|---|---|
| Skill | Does the skill still make the agent behave as specified? | Re-run B and C on the same cases |
| Artifact | Is the produced code or document worse? | Execution tests, deterministic checks, blinded judge |
| Trigger | Does it fire when it should, and only then? | Trigger queries, 3 runs each |
| Integration | Does it collide with other installed skills? | Collection checks above |

## Changing criteria

- **Freeze.** Criteria are frozen once a baseline has run.
- **Legitimate changes.** A new requirement, an assertion that was wrong, or a flaky grader.
- **Procedure:**
  1. Make the change in its own commit, with the reason.
  2. Re-run the previous version under the new criteria.
  3. Compare like with like.
- **Re-check scores after any criteria change.** Removing a case, loosening an assertion or switching to a more lenient grader can raise a pass rate with no improvement to the skill. Recompute the old version's score under the same criteria before claiming one.

## Turning a reported failure into a regression case

1. Reproduce it: write the case and run it on the current version. It must fail.
2. Add it to `evals.json` as a dev case, citing the report.
3. Fix the skill, then re-run the whole suite. The new case must pass with no other regressions.

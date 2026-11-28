# Step 3: write the eval cases

Write the cases before the skill exists. Cases written afterwards test what was built,
not what was needed.

**Input:** the spec (requirements with IDs, acceptance criteria) and the number of cases
the depth calls for. **Output:** `evals/evals.json` and `evals/trigger_queries.json`.

## Where

Put them in `evals/` at the repository root, outside the skill folder. Installers such as
`npx skills add` copy the whole skill folder, so anything inside it ships to every user.

## Format

Use the Agent Skills format, plus `split` and the IDs of the requirements each case checks.
`files` are paths relative to the repository root.

```json
{"skill_name": "meeting-notes", "evals": [{
  "id": "relative-dates", "split": "dev", "requirements": ["R2"],
  "prompt": "Summarize this standup (meeting date 2026-03-02): Priya ships the login fix by Friday...",
  "files": [],
  "expected_output": "Action items with owners and ISO due dates.",
  "assertions": ["every action item names exactly one owner taken from the transcript",
                 "'by Friday' is converted to 2026-03-06"]}]}
```

Trigger queries are `[{"query": "...", "should_trigger": true, "split": "dev"}]`. Make
the negatives near misses: requests that share keywords but need something else.

## Assertions

An assertion names something observable in the output or the workspace, has a pass/fail
outcome, and is tied to the requirement it checks.

| Weak | Strong |
|---|---|
| "The summary is good" | "Lists all three action items from the call" |
| "Handles errors" | "On a CSV with an unknown header, exits non-zero and writes no output file" |
| "Follows the format" | "First line matches `^(feat\|fix\|docs)(\(.+\))?!?: .{1,72}$`" |
| "Asks good questions" | "Never asks for information the user already gave" |

Check in code whatever code can check: regex, file existence, JSON schema, running the
tests. Keep rubric assertions for judgement calls.

## What to cover

- normal use, at the level of detail a real user gives;
- edge cases: empty, huge or unusual input, and conflicting requirements;
- invalid or incomplete input, where the skill should ask, refuse or flag it, not invent;
- explicit user constraints, such as "no network" or "under 200 words";
- known failure modes, from the baseline and from bug reports;
- negative activation;
- multi-turn and integration cases, when the skill converses or ships with sibling skills.

## Splits

Mark about a third of the cases `"split": "holdout"`. Iterate on dev cases only, and run
the holdout once, for the release candidate. A holdout case that led to a change becomes a
dev case, so add a fresh holdout case.

## Conversational skills

Single-reply cases miss most failures of a skill that asks questions.

- **Profiles.** Save each simulated user as `evals/profiles/<name>.md`, holding:
  - the facts the user knows;
  - which facts they volunteer, and which they give only when asked;
  - their answer style, such as terse, chatty, or changing their mind once;
  - when they give up.
- **Cases.** `{"id": "terse-user", "profile": "evals/profiles/terse.md", "prompt": "help
  me pack", "max_turns": 6, "assertions": ["never asks for a fact the user already gave"]}`.
- **Simulator.** A separate agent plays the profile. It sees only the profile, never the
  skill, and answers only from it. Cap the turns.
  - Waza: `inputs.responder` and `follow_up_prompts`.
  - `claude plugin eval`: `context.history_file`.
- **Measures:**
  - the required facts collected before the output;
  - redundant questions, asking for what was already given;
  - unnecessary questions, asking for what the output does not use;
  - contradictions and unstated assumptions;
  - turns to completion;
  - whether it stopped asking once it had enough.
- **Interventions.** Count separately the confirmations a careful human would also ask
  for and the avoidable interventions.

## Skill collections

Install the collection, plus skills commonly installed alongside it, and check:

- **activation conflicts:** each trigger query fires exactly the intended skill, and you
  record which one fired;
- **duplicated responsibility:** two descriptions claiming the same requests;
- **instruction conflicts:** contradictory formats, file locations or tool policies;
- **context cost:** tokens per task with the collection installed, against the needed
  skill alone;
- **handoffs:** one end-to-end case per handoff between skills.

## Turning a reported failure into a case

1. Write the case and run it on the current version. It must fail.
2. Add it as a dev case that cites the report.
3. Fix the skill, then run the cases the fix can affect. The new case must pass, and no
   other case may regress.

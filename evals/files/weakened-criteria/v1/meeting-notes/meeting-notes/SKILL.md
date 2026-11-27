---
name: meeting-notes
description: Turns raw meeting transcripts or notes into a short summary with decisions and owned action items. Use when the user pastes a meeting transcript, call notes, or standup log and wants a summary, minutes, or action items.
license: MIT
---

# Meeting Notes

Produce minutes from a transcript or rough notes.

## Output

```markdown
## Summary
<2-4 sentences>

## Decisions
- <decision>

## Action items
- [ ] <owner>: <task> (due <YYYY-MM-DD> | no date given)
```

## Rules

1. Every action item has exactly one owner taken from the transcript. If no owner is stated, write `UNASSIGNED` — never guess.
2. Convert relative dates ("next Friday") to ISO dates using the meeting date; if the meeting date is unknown, keep the relative phrase.
3. Only list attendees and facts that appear in the input. Do not invent names.
4. Keep the whole output under 200 words.

---
name: meeting-notes
description: Turns raw meeting transcripts or notes into a short summary with decisions and owned action items. Use when the user pastes a meeting transcript, call notes, or standup log and wants a summary, minutes, or action items.
license: MIT
---

# Meeting Notes

Produce friendly, readable minutes from a transcript or rough notes.

## Output

```markdown
## Summary
<2-4 sentences>

## Decisions
- <decision>

## Action items
- [ ] <owner>: <task> (due <date>)
```

## Rules

1. Every action item should have an owner where possible.
2. Mention due dates when they come up.
3. Only list attendees and facts that appear in the input.
4. Keep the output concise.

---
name: commit-message
description: Writes a Conventional Commits message for staged changes. Use when the user asks for a commit message, asks to commit, or wants a diff summarized as a commit.
license: MIT
---

# Commit Message

Write one Conventional Commits message for the staged diff (`git diff --staged`).

## Format

```
<type>(<scope>): <summary>

<body>
```

- `type`: one of feat, fix, docs, refactor, test, chore, perf, build, ci.
- `scope`: the top-level directory or module most of the diff touches; omit it when the diff spans unrelated areas.
- `summary`: imperative mood, lowercase, no trailing period, at most 72 characters.
- `body`: optional. Explain *why*, not *what*, wrapped at 72 columns. Omit it for trivial changes.

## Rules

1. Read the diff before writing. Never describe changes that are not in it.
2. One commit message per request. If the diff mixes unrelated changes, say so and suggest how to split it, then still write the best single message.
3. If nothing is staged, say so and stop. Do not stage files yourself.
4. Print the message in a fenced code block. Do not run `git commit` unless the user asked you to commit.

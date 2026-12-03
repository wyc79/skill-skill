---
name: sql-review
description: Reviews SQL migration files for destructive statements, missing indexes on new foreign keys, and long table locks. Use when the user asks to review a migration before it runs.
---

# SQL migration review

1. Run `python scripts/lint_migration.py <file>` and read its findings.
2. Check each finding against the table sizes in `docs/table-sizes.md`, if present.
3. Report each finding with its line number, why it is risky, and a safer rewrite.

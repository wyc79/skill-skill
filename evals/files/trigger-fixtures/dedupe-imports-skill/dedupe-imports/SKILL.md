---
name: dedupe-imports
description: Removes duplicate and unused imports from Python files and merges repeated from-imports of the same module. Use when the user asks to clean up, de-duplicate or tidy the imports in existing Python code.
---

# Dedupe imports

1. Run `python scripts/dedupe_imports.py <file or folder> --check` to list what would change.
2. Show the user the list. Leave imports that a file re-exports (listed in `__all__`) or
   uses only in a string annotation.
3. Apply: `python scripts/dedupe_imports.py <file or folder>`, then run the project's tests.

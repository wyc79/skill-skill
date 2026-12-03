---
name: changelog
description: Changelog helper.
---

# Changelog

1. Run `git log --merges --pretty=format:'%s' <last-tag>..HEAD` to list merged pull requests.
2. Group them under Added, Changed, Fixed and Removed (Keep a Changelog).
3. Write one line per change in the imperative mood, with the PR number at the end.
4. Insert the new section at the top of CHANGELOG.md under a heading with the version and today's date.

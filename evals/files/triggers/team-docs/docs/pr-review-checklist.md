# PR review checklist

Every reviewer goes through this list before approving.

1. The PR description says why the change is needed, not only what changed.
2. New public functions have docstrings and at least one test.
3. No secrets, tokens or customer data in the diff, fixtures or logs.
4. Database migrations are reversible, or the PR says why not.
5. Feature flags guard user-visible changes that are not ready for everyone.
6. Error messages tell the user what to do next.
7. Dependencies added to requirements.txt are pinned and licence-checked.
8. The PR touches one concern; unrelated refactors go in their own PR.

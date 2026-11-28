# PRD: Release-notes skill

Owner: Developer Experience team · Status: approved for v1

## 1. Background

Our release notes are written by hand from `git log` and vary wildly between releases.
We want an agent skill that drafts them from the commits between two tags.

## 2. Requirements

**REQ-1 Input.** The skill takes two git refs (previous tag and new tag) and reads the
commits between them. If only one ref is given, it uses the most recent earlier tag.

**REQ-2 Conventional Commits.** Commits are parsed as Conventional Commits. Commits that do
not follow the convention go into an "Other changes" group instead of being dropped.

**REQ-3 Grouping.** Entries are grouped by type in this order: Breaking changes, Features,
Fixes, Performance, Other changes. Empty groups are omitted.

**REQ-4 Breaking changes first.** Any commit with `!` or a `BREAKING CHANGE:` footer appears in
the Breaking changes group with a one-line migration hint taken from the footer.

**REQ-5 Noise.** `chore`, `ci`, `test` and `style` commits are excluded unless the user asks
for a full changelog.

**REQ-6 Links.** Each entry links to its pull request when the commit message references one
(`#123`); otherwise to the commit hash.

**REQ-7 Contributors.** The notes end with a deduplicated contributors list.

**REQ-8 Length.** Keep the release notes short and readable.

## 3. Out of scope for v1

- **REQ-9 Publishing.** Creating the GitHub release or posting to Slack is out of scope;
  the skill only drafts text.

## 4. Open questions

- Should the skill suggest the next semantic version from the commit types? (Undecided.)

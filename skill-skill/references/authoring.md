# Step 5: write the skill

**Input:** the spec, the eval cases and the failures the baseline showed. **Output:** a
valid skill folder.

## Layout

```text
<repo>/                     # one repo per skill or per family of related skills
├── README.md  LICENSE  .gitignore   # new repos: all three; MIT unless the user names another
├── <skill-name>/           # the installable unit; sibling folders for a family
│   ├── SKILL.md
│   ├── references/         # only if needed
│   ├── scripts/            # only if needed: deterministic steps
│   └── assets/             # only if needed: templates or files used at runtime
└── evals/                  # evals.json, trigger_queries.json, results/ (raw runs gitignored)
```

- A new skill gets this layout. Inside an existing project, put the layout in a new
  subfolder (`<skill-name>-skill/`), not in the project root.
- A change to an existing skill repository keeps its layout. Add only the files the change
  needs. A missing LICENSE, requirements file or trigger set is something to suggest, not
  to add unasked.
- Never migrate, merge or move projects without explicit authorization.

## Frontmatter

- `name` matches the folder: 1–64 characters, `a-z0-9-`, no leading, trailing or double
  hyphen.
- `description`, at most 1024 characters, says what the skill does and when to use it,
  with trigger phrases and exclusions.
- **Description wording: a proposal, not yet a rule.** Leave out a summary of the skill's
  steps. If the agent tends to do the task itself instead of loading the skill, name the
  risk: "even when it looks simple, because <risk>". One evaluation saw trigger rates rise
  after this edit, but other edits were made at the same time. Treat it as a candidate edit,
  and keep it only if the trigger eval shows a gain.
- Optional fields: `license`, `compatibility`, `metadata` (put `version` here) and
  `allowed-tools`.

## Body

- Write instructions that fix the failures the baseline showed, and nothing the model
  already does.
- When an instruction has the agent read a value, name the exact key or command
  (`jq .enabledPlugins ~/.claude/settings.json`), not only the file. Told only the file, an
  agent read its first 50 lines and missed the key, which was on line 115.
- State each rule once, where it applies. Skip sections that restate rules, such as
  red-flag or anti-pattern tables, unless an eval shows the agent breaking a rule that is
  already written.
- Keep SKILL.md under 500 lines, and shorter where possible. Create no empty folders or
  placeholders.

## SKILL.md as a map

SKILL.md holds what every task needs: the workflow, the rules that apply throughout, the
output contract, and a link to each reference. Detail goes in references, which are read
when needed.

- **What stays in SKILL.md.** An agent reads a reference only when it decides to, and it
  often does not. So anything it must do even without opening the reference stays in
  SKILL.md: each step's required decisions and outputs, and the rules that hold
  throughout. References say how to do it.
- **One reference per task.** Give a step or task its own reference when its detail is
  long or a subagent does it. Name the file after the task.
- **References stand alone.** A reference states its inputs, what to do, its output, and
  the rules that apply to it. Someone given only that file can do the task.
- **Subagents get one file.** When the workflow hands independent tasks to subagents, the
  orchestrator gives each subagent the path of its task's reference and its inputs, not
  SKILL.md. This route is reliable, because the subagent is told to read the file. Each
  subagent loads only its own task, and the main context does not grow with every task's
  detail.
- **Per-environment detail.** Put detail that differs by environment (runtime, OS, tool) in
  one reference per environment, so an agent reads only its own.
- **One level deep.** Link every reference from SKILL.md.

## Scripts

- Put deterministic work in `scripts/`, called through an interpreter
  (`python scripts/x.py`).
- When a skill is mostly a script, its unit tests (SKILL.md step 5) are the main evidence.
  Agent runs then check only that the agent calls the script correctly.

## Validate

Run `skills-ref validate <skill-dir>` or `waza check <skill-dir>` (setup in
[validation.md](validation.md)). If neither is available, say so, parse the front matter
with a YAML parser, and check the rules above against the parsed values:

```bash
python -c "import sys, yaml; print(yaml.safe_load(open(sys.argv[1], encoding='utf-8').read().split('---')[1]))" <skill-dir>/SKILL.md
```

Checking by eye misses YAML errors. An unquoted `: ` inside the description, for example,
breaks the front matter.

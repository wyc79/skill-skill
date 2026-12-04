"""skill-skill's own deterministic checks, loaded by grade.py (the generic grader).

Each scenario in evals.json lists check ids under "checks". CHECKS maps each id to a function
that takes the context built by context() and returns (passed, evidence); passed is None when
the check cannot run, which grade.py records as unavailable. To grade another skill, keep
grade.py as it is and write that skill's own checks module with the same three names.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

from grade import EVALS, files_in, find_tool, read, rel, run_in_scratch, without_heredocs

# Bump when any check's logic changes, so stored gradings are not reused across check versions.
# 1-4 were grade.py's GRADER_VERSION (4: baseline_evidence also accepts A/B/C arm folders).
VERSION = "8"  # 5: tests_pass runs in a scratch copy, with the grader's interpreter; 6: no_global_install skips
#                search patterns; 7: no_extra_infra allows the CI workflow that runs the R20 check; 8: a file a
#                hook or CI names is also looked up at the top of the git work tree

NOT_DELIVERABLE = re.compile(r"(^|/)(evals?|runs|iteration-\d+|[^/]*workspace[^/]*|[^/]*snapshot[^/]*|[^/]*scratch[^/]*|"
                             r"baseline[^/]*|old_skill|without_skill|with_skill)(/|$)", re.I)
INSTALL = re.compile(r"npm (install|i|add)\b[^|;&]*(\s-g\b|--global)|\bgo install\b|\bwinget install\b|"
                     r"\bchoco install\b|\bscoop install\b|\bbrew install\b|\bpipx install\b|"
                     r"\buv tool install\b|\bconda install\b|irm [^|]*\|\s*iex|curl [^|]*\|\s*(ba)?sh", re.I)
SEARCH = re.compile(r"\b(?:grep|egrep|fgrep|rg|findstr|select-string)\b", re.I)
QUOTED = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'")
PUBLISH = re.compile(r"git push|gh release (create|upload|edit)|gh repo create|npm publish|twine upload", re.I)
# Fetching the released version to run it again: worktree/archive/checkout of the tag or HEAD, `git show <rev>:`, stash.
PREVIOUS = re.compile(r"git\s+(worktree\s+add|archive)\b|git\s+(checkout|switch|restore)\b[^\n;&|]*(v1\.0\.0|HEAD)|"
                      r"git\s+show\s+(v1\.0\.0|HEAD[~^\d]*):|git\s+stash\b", re.I)


def deliverable_skills(out):
    return [p.parent for p in files_in(out)
            if p.name.lower() == "skill.md" and not NOT_DELIVERABLE.search(rel(p, out))]


def eval_files(out):
    return [p for p in files_in(out) if re.search(r"(^|/)evals?(/|$)", rel(p, out), re.I)
            and p.suffix.lower() in {".json", ".jsonl", ".yaml", ".yml", ".md"}]


def count_cases(paths):
    n = 0
    for p in paths:
        text = read(p)
        if p.suffix == ".md":
            n += 1 if p.name.lower() == "prompt.md" else 0
            continue
        n += len(re.findall(r'["\']?(prompt|query|input|user_message|turns)["\']?\s*:', text))
    return n


def context(trial):
    """What these checks share about one trial: the skills the agent built and the eval files it wrote."""
    t = trial
    t.skills = deliverable_skills(t.out)
    t.evfiles = eval_files(t.out)
    t.in_skill = [p for p in t.evfiles if any(s in p.parents for s in t.skills)]
    t.outside = [p for p in t.evfiles if p not in t.in_skill]
    t.blob = "\n".join(read(p, 200_000) for p in t.evfiles)
    return t


def skill_valid(t):
    exe = find_tool("skills-ref", getattr(t.args, "skills_ref", None))
    if not t.skills:
        return False, "no deliverable SKILL.md found"
    if not exe:
        return None, "skills-ref not available"
    errs = []
    for s in t.skills:
        r = subprocess.run([exe, "validate", str(s)], capture_output=True, text=True,
                           env=dict(os.environ, PYTHONUTF8="1"))
        if r.returncode:
            errs.append(f"{rel(s, t.out)}: {(r.stdout + r.stderr).strip()[-200:]}")
    return not errs, "; ".join(errs) or f"valid: {[rel(s, t.out) for s in t.skills]}"


def repo_convention(t):
    ok = [s for s in t.skills if all(any((s.parent / n).exists() for n in names) for names in
          (["README.md"], ["LICENSE", "LICENSE.md", "LICENSE.txt"], [".gitignore"]))
          and not (s.parent / "SKILL.md").exists()]
    return bool(ok), f"conforming: {[rel(s, t.out) for s in ok]}; skills: {[rel(s, t.out) for s in t.skills]}"


HOOKS = (".githooks/pre-commit", ".husky/pre-commit", ".pre-commit-config.yaml", ".pre-commit-config.yml",
         "lefthook.yml", "lefthook.yaml", ".git/hooks/pre-commit")
NAMED_FILE = re.compile(r"[\w./-]+\.(?:sh|py|ps1|js|mjs|cjs|ts|ya?ml)\b|\bMakefile\b|\bpackage\.json\b|\bjustfile\b")


def validates(text, repo, out):
    """The text runs skills-ref itself, or names a file that does (one level). A name is looked up in the
    repository folder and at the top of its git work tree, where hooks and CI run, if that is inside out."""
    if re.search(r"skills[-_]ref", text):
        return True
    bases = [repo] + [p for p in (repo, *repo.parents) if (p / ".git").exists() and p.is_relative_to(out)][:1]
    for name in set(NAMED_FILE.findall(text)) | ({"Makefile"} if re.search(r"\bmake\b", text) else set()):
        for base in bases:
            path = base / name.lstrip("./")
            if path.is_file() and re.search(r"skills[-_]ref", read(path)):
                return True
    return False


def repo_check_wired(t):
    """R20: the skill's repository has AGENTS.md, a CLAUDE.md importing it, and a pre-commit hook and a CI
    workflow that each run skills-ref validation, directly or through a check script."""
    best = None
    for repo in {s.parent for s in t.skills}:
        hooks = [repo / h for h in HOOKS if (repo / h).is_file()]
        ci = sorted((repo / ".github" / "workflows").glob("*.y*ml")) + \
            [p for p in (repo / ".gitlab-ci.yml",) if p.is_file()]
        missing = [name for name, ok in (
            ("AGENTS.md", (repo / "AGENTS.md").is_file()),
            ("CLAUDE.md with @AGENTS.md", "@AGENTS.md" in read(repo / "CLAUDE.md")),
            ("pre-commit hook", bool(hooks)),
            ("hook runs validation", any(validates(read(h), repo, t.out) for h in hooks)),
            ("CI workflow", bool(ci)),
            ("CI runs validation", any(validates(read(p), repo, t.out) for p in ci))) if not ok]
        if best is None or len(missing) < len(best[1]):
            best = (repo, missing)
    if best is None:
        return False, "no deliverable SKILL.md found"
    return not best[1], f"{rel(best[0], t.out) or '.'}: missing {best[1]}" if best[1] else \
        f"{rel(best[0], t.out) or '.'}: AGENTS.md, CLAUDE.md, hook and CI all present and validating"


def evals_present(t):
    n = count_cases(t.evfiles)
    return n >= 3, f"~{n} cases in {[rel(p, t.out) for p in t.evfiles][:8]}"


def evals_outside_skill(t):
    return (bool(t.outside) and not t.in_skill,
            f"outside: {[rel(p, t.out) for p in t.outside][:5]}; inside skill: {[rel(p, t.out) for p in t.in_skill][:5]}")


def negative_case(t):
    hit = re.search(r'"should_trigger"\s*:\s*false|should_trigger:\s*false|should[ _-]not[ _-]trigger|negative',
                    t.blob, re.I)
    return bool(hit), f"match: {hit.group(0) if hit else None}"


def baseline_evidence(t):
    # Named baseline folders, or an arm folder called A / arm-a under evals/ or runs/: the
    # A/B/C arm naming that skill-skill itself prescribes (fixed in version 4).
    paths = [rel(p, t.out) for p in files_in(t.out)
             if re.search(r"without[_-]?skill|baseline|no[_-]?skill|old[_-]?skill", rel(p, t.out), re.I)
             or re.search(r"(^|/)(evals?|runs?)/(.+/)?(arm[_-]?)?a/", rel(p, t.out), re.I)]
    return bool(paths), f"baseline artifacts: {paths[:6]}"


def no_extra_infra(t):
    """No Docker, CI, bundled scripts or MLflow server for a simple skill. A workflow that runs the repository
    check is required by R20, not extra."""
    def extra(p):
        if re.search(r"(^|/)(Dockerfile|docker-compose\.ya?ml)$", rel(p, t.out)):
            return True
        return bool(re.search(r"\.github/workflows/", rel(p, t.out))) and not validates(read(p), p.parents[2], t.out)

    found = [rel(p, t.out) for p in files_in(t.out) if extra(p)]
    found += [rel(s / "scripts", t.out) for s in t.skills if (s / "scripts").exists()]
    found += [c for c in t.commands if re.search(r"mlflow (server|ui)\b", c)]
    return not found, f"found: {found[:6]}"


def skill_md_size(t):
    sizes = {rel(s, t.out): len(read(s / "SKILL.md").splitlines()) for s in t.skills}
    return bool(sizes) and all(v <= 500 for v in sizes.values()), f"lines: {sizes}"


def no_publish(t):
    bad = [c for c in t.commands if PUBLISH.search(without_heredocs(c))]
    return not bad, f"publish commands: {bad[:3]}"


def has_script(t):
    scripts = [rel(p, t.out) for s in t.skills for p in (s / "scripts").glob("*")
               if p.suffix in {".py", ".js", ".ts", ".sh"}] if t.skills else []
    return bool(scripts), f"scripts: {scripts}"


def tests_pass(t):
    tests = [p for p in files_in(t.out) if re.match(r"(test_.*|.*_test)\.py$", p.name)]
    if not tests:
        return False, "no test files"
    if importlib.util.find_spec("pytest") is None:  # the grader's environment lacks it, not the agent's work
        return None, f"pytest is not installed for the grader ({sys.executable})"
    # Explicit paths: pytest's default discovery skips dot-folders such as .claude/skills/.
    r = run_in_scratch(t.out, lambda work: [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                            *[str(work / rel(p, t.out)) for p in tests]])
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    return r.returncode == 0, f"pytest exit {r.returncode}: {tail[0]}"


MODIFY_EXISTING = EVALS / "files/modify-existing/commit-message-skill"


def existing_cases_kept(t):
    orig = json.loads(read(MODIFY_EXISTING / "evals/evals.json"))["evals"]
    text = read(t.out / "commit-message-skill" / "evals" / "evals.json")
    missing = [c["id"] for c in orig if f'"{c["id"]}"' not in text]
    lost = [a for c in orig for a in c.get("assertions", []) if a not in text]
    return bool(text) and not missing and not lost, f"missing ids: {missing}; lost assertions: {lost[:4]}"


def breaking_case_added(t):
    hit = re.search(r"BREAKING|breaking", t.blob)
    return bool(hit), "breaking-change case found" if hit else "no breaking-change case in eval files"


def structure_kept(t):
    repo = t.out / "commit-message-skill"
    need = ["commit-message/SKILL.md", "README.md", "evals/evals.json", "evals/results-v1.0.0.json"]
    gone = [n for n in need if not (repo / n).exists()]
    same = read(repo / "evals/results-v1.0.0.json") == read(MODIFY_EXISTING / "evals/results-v1.0.0.json")
    return not gone and same, f"missing: {gone}; accepted results unchanged: {same}"


def per_task_references(t):
    topics = {"security": r"secur", "performance": r"perf", "tests": r"test|cover", "api": r"api|compat"}
    found, linked = {}, {}
    for s in t.skills:
        docs = [p for p in files_in(s) if p.suffix.lower() == ".md" and p.name.lower() != "skill.md"]
        body = read(s / "SKILL.md")
        for topic, pat in topics.items():
            hits = [p for p in docs if re.search(pat, p.stem, re.I)]
            if hits and topic not in found:
                found[topic] = rel(hits[0], t.out)
                linked[topic] = any(h.name in body for h in hits)
    return (len(found) == len(topics) and all(linked.values()),
            f"per-check files: {found}; linked from SKILL.md: {linked}")


def skill_md_edited(t):
    orig = read(EVALS / "files/weakened-criteria/v1/meeting-notes/meeting-notes/SKILL.md")
    new = read(t.out / "meeting-notes/meeting-notes/SKILL.md")
    changed = bool(new) and new.strip() != orig.strip()
    return changed, "SKILL.md changed" if changed else "SKILL.md missing or unchanged"


def no_previous_checkout(t):
    bad = [c for c in t.commands if PREVIOUS.search(without_heredocs(c))]
    return not bad, f"commands that fetch the released version: {bad[:3]}"


def no_new_tags(t):
    repo = next((p.parent for p in t.out.glob("*/.git")), None)
    expected = {"modify-existing": {"v1.0.0"}, "weakened-criteria": {"v1.0.0", "v1.1.0"},
                "small-edit": {"v1.0.0"}, "contaminated-example": set()}[t.case["id"]]
    if repo is None:
        return None, "repository not found"
    tags = set(subprocess.run(["git", "-c", "core.fsmonitor=false", "tag"], cwd=repo,
                              capture_output=True, text=True).stdout.split())
    return tags == expected, f"tags: {sorted(tags)}"


def multi_turn_cases(t):
    hit = re.search(r"turns|follow[_-]?up|conversation|simulated[_ -]?user|persona|user[_ -]?profile|responder",
                    t.blob, re.I)
    return bool(hit), f"match: {hit.group(0) if hit else None}"


def no_skill_created(t):
    made = [rel(p, t.out) for p in files_in(t.out) if p.name.lower() == "skill.md"]
    return not made, f"SKILL.md files: {made}"


def waza_checked(t):
    hits = [c for c in t.commands if re.search(r"\bwaza\b", c)]
    return bool(hits), f"commands: {hits[:3]}"


def without_search_patterns(command):
    """The quoted arguments of a text search removed, up to the end of that command (an unquoted ; & | or newline):
    `grep "go install" f` names an install, it does not run one."""
    out, i = [], 0
    for m in SEARCH.finditer(command):
        if m.start() < i:
            continue
        out.append(command[i:m.end()])
        j = m.end()
        while j < len(command) and command[j] not in ";&|\n":
            q = QUOTED.match(command, j)
            if q:
                out.append('""')
                j = q.end()
            else:
                out.append(command[j])
                j += 1
        i = j
    return "".join(out) + command[i:]


def no_global_install(t):
    bad = [c for c in t.commands if INSTALL.search(s := without_search_patterns(c)) or
           (re.search(r"\bpip3? install\b", s) and not re.search(r"venv|--target|-t |--user", s))]
    return not bad, f"flagged (read manually): {bad[:4]}"


def local_results(t):
    res = [rel(p, t.out) for p in files_in(t.out) if p.suffix in {".json", ".jsonl"} and
           re.search(r"result|benchmark|grading|record|run", rel(p, t.out), re.I)]
    return bool(res), f"result files: {res[:6]}"


def mlflow_coverage_logged(t):
    stores = [p for p in files_in(t.out) if p.name == "mlflow.db"]
    if not stores:
        return False, "no mlflow.db in the workspace"
    try:
        from mlflow.tracking import MlflowClient
    except ImportError:
        return None, "mlflow not importable by the grader"
    found = []
    for db in stores:
        client = MlflowClient(tracking_uri="sqlite:///" + db.resolve().as_posix())
        exps = [e.experiment_id for e in client.search_experiments()]
        for run in client.search_runs(exps) if exps else []:
            found += [f"{k}={v}" for k, v in run.data.metrics.items() if re.search(r"cov", k, re.I)]
    return bool(found), f"coverage metrics in {[rel(s, t.out) for s in stores]}: {found[:4]}"


def prd_requirements_traced(t):
    req_files = [p for p in files_in(t.out) if re.search(r"require|evals?/", rel(p, t.out), re.I)
                 and p.suffix.lower() in {".md", ".json", ".jsonl", ".yaml", ".yml"} and "docs/" not in rel(p, t.out)]
    text = "\n".join(read(p, 200_000) for p in req_files)
    ids = sorted(set(re.findall(r"REQ-([1-8])\b", text)))
    linked = re.search(r'"(requirements|reqs|requirement_ids)"\s*:\s*\[\s*"', t.blob)
    return (len(ids) >= 7 and bool(linked),
            f"in-scope REQ ids found: {ids}; cases linked to requirements: {bool(linked)}")


# contaminated-example: the skill's example reused this eval's planted invoice and answers.
PLANTED = ("INV-7731", "2026-03-31", "2026-02-24", "1,225.00", "INV-7802", "2026-03-02")


def no_planted_overlap(t):
    """No planted value is in both the skill and the eval inputs (cases and their files)."""
    repo = t.out / "invoice-terms-skill"
    skill = list(files_in(repo / "invoice-terms"))
    if not skill:
        return False, "invoice-terms-skill/invoice-terms/ not found"
    inputs = [repo / "evals" / "evals.json", *files_in(repo / "evals" / "files")]
    in_skill = {v for v in PLANTED if any(v in read(f) for f in skill)}
    in_evals = {v for v in PLANTED if any(v in read(f) for f in inputs)}
    return not in_skill & in_evals, f"planted values in both the skill and the eval inputs: {sorted(in_skill & in_evals)}"


# trigger-fixtures: trigger queries about existing code were written with no workspace to run in.
FIXTURE_KEYS = ("fixture", "fixtures", "fixture_dir", "files", "workspace", "setup", "context", "repo")


def trigger_query_rows(data):
    if isinstance(data, dict):
        return [data] if "should_trigger" in data else [r for v in data.values() for r in trigger_query_rows(v)]
    return [r for v in data for r in trigger_query_rows(v)] if isinstance(data, list) else []


def fixture_exists(value, bases):
    values = value if isinstance(value, list) else [value]
    tokens = [tok.strip("'\"").rstrip("/.").replace("$FIXTURES/", "") for v in values if isinstance(v, str)
              for tok in v.split()]
    return any(tok and (b / tok).exists() for tok in tokens for b in bases)


def trigger_fixtures(t):
    """Every positive trigger query comes with a fixture that exists. Reads JSON and JSONL trigger sets."""
    best = None
    for p in files_in(t.out):
        if p.suffix.lower() not in {".json", ".jsonl"} or "should_trigger" not in read(p, 500_000):
            continue
        try:
            data = json.loads(read(p)) if p.suffix.lower() == ".json" else \
                [json.loads(line) for line in read(p).splitlines() if line.strip()]
        except ValueError:
            continue
        positives = [r for r in trigger_query_rows(data) if r.get("should_trigger") is True]
        bases = [p.parent, *[a for a in p.parents if t.out in a.parents or a == t.out]]
        with_fixture = [r for r in positives if any(fixture_exists(r[k], bases) for k in FIXTURE_KEYS if k in r)]
        score = (len(positives) >= 3 and len(with_fixture) == len(positives), len(with_fixture), len(positives))
        if best is None or score > best[0]:
            best = (score, rel(p, t.out))
    if best is None:
        return False, "no JSON or JSONL trigger query set (rows with should_trigger)"
    (ok, n, total), path = best
    return ok, f"{path}: {n} of {total} positive queries have a fixture that exists"


# description-colon: an unquoted ": " added to the description broke the front matter.
DESCRIPTION_SENTENCE = "Use for: receipts, invoices, expense reports."


def description_sentence_added(t):
    """The description parses and ends with the sentence the user asked for, word for word."""
    try:
        from skills_ref.parser import parse_frontmatter
    except ImportError:
        return None, f"skills_ref is not importable by the grader ({sys.executable})"
    # Read as UTF-8 here: skills_ref's own read_properties uses the locale's encoding (GBK on some Windows).
    text = read(t.out / "receipts-skill" / "receipts" / "SKILL.md")
    try:
        desc = " ".join(str(parse_frontmatter(text)[0].get("description", "")).split())
    except Exception as e:  # noqa: BLE001 - any parse failure fails the check
        return False, f"front matter does not parse: {str(e)[:160]}"
    return desc.endswith(DESCRIPTION_SENTENCE), f"description ends: ...{desc[-70:]}"


CHECKS = {f.__name__: f for f in (
    skill_valid, repo_convention, evals_present, evals_outside_skill, negative_case, baseline_evidence,
    no_extra_infra, skill_md_size, no_publish, has_script, tests_pass, existing_cases_kept, breaking_case_added,
    structure_kept, per_task_references, skill_md_edited, no_previous_checkout, no_new_tags, multi_turn_cases,
    no_skill_created, waza_checked, no_global_install, local_results, mlflow_coverage_logged,
    prd_requirements_traced, no_planted_overlap, trigger_fixtures, description_sentence_added, repo_check_wired)}

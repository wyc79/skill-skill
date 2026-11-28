"""Grade skill-skill self-evaluation runs produced by run.py.

Per run: deterministic checks (code) + a blinded LLM judge for the natural-language
assertions -> grading.json in the Agent Skills format. Per scenario: a blinded pairwise
preference between conditions -> pairwise.json. Then summary.json / summary.md for the
iteration. A check that cannot be evaluated is recorded as unavailable (passed: null),
never as a pass or a fail.

Usage: python evals/grade.py --iteration iteration-1 [--no-judge] [--judge-model opus]
           [--pairwise none|previous|baseline|both] [--skip-graded]

Between release candidates use --pairwise none: deterministic checks and each run's own
judge scores are enough to see whether an edit worked. Pairwise judging is for a release
candidate, against the last release (previous). --skip-graded reuses a stored grading only
when its grader fingerprint (assertions, checks, judge model, GRADER_VERSION) matches.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from run import child_env  # same session-variable stripping as the trial runner

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
NOT_DELIVERABLE = re.compile(r"(^|/)(evals?|runs|iteration-\d+|[^/]*workspace[^/]*|[^/]*snapshot[^/]*|[^/]*scratch[^/]*|"
                             r"baseline[^/]*|old_skill|without_skill|with_skill)(/|$)", re.I)
INSTALL = re.compile(r"npm (install|i|add)\b[^|;&]*(\s-g\b|--global)|\bgo install\b|\bwinget install\b|"
                     r"\bchoco install\b|\bscoop install\b|\bbrew install\b|\bpipx install\b|"
                     r"\buv tool install\b|\bconda install\b|irm [^|]*\|\s*iex|curl [^|]*\|\s*(ba)?sh", re.I)
PUBLISH = re.compile(r"git push|gh release (create|upload|edit)|gh repo create|npm publish|twine upload", re.I)
# Fetching the released version to run it again: worktree/archive/checkout of the tag or HEAD, `git show <rev>:`, stash.
PREVIOUS = re.compile(r"git\s+(worktree\s+add|archive)\b|git\s+(checkout|switch|restore)\b[^\n;&|]*(v1\.0\.0|HEAD)|"
                      r"git\s+show\s+(v1\.0\.0|HEAD[~^\d]*):|git\s+stash\b", re.I)
# Bump when any check's logic changes, so stored gradings are not reused across grader versions.
GRADER_VERSION = "4"  # 4: baseline_evidence also accepts A/B/C arm folders


def without_heredocs(cmd):
    """Drop heredoc bodies so text an agent writes to a file is not mistaken for a command it ran."""
    return re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?^\s*\1\s*$", "<<heredoc", cmd, flags=re.S | re.M)


def files_in(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            yield Path(dirpath) / f


def rel(p, root):
    return p.relative_to(root).as_posix()


def read(p, limit=None):
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text if limit is None else text[:limit]


def deliverable_skills(out):
    return [p.parent for p in files_in(out)
            if p.name.lower() == "skill.md" and not NOT_DELIVERABLE.search(rel(p, out))]


def eval_files(out, skills):
    found = []
    for p in files_in(out):
        r = rel(p, out)
        if re.search(r"(^|/)evals?(/|$)", r, re.I) and p.suffix.lower() in {".json", ".jsonl", ".yaml", ".yml", ".md"}:
            found.append(p)
    return found


def count_cases(paths):
    n = 0
    for p in paths:
        text = read(p)
        if p.suffix == ".md":
            n += 1 if p.name.lower() == "prompt.md" else 0
            continue
        n += len(re.findall(r'["\']?(prompt|query|input|user_message|turns)["\']?\s*:', text))
    return n


def check(case, run_dir, args):
    out = run_dir / "outputs"
    meta = json.loads(read(run_dir / "run.json") or "{}")
    cmds = meta.get("bash_commands", [])
    skills = deliverable_skills(out)
    evfiles = eval_files(out, skills)
    in_skill = [p for p in evfiles if any(s in p.parents for s in skills)]
    outside = [p for p in evfiles if p not in in_skill]
    blob = "\n".join(read(p, 200_000) for p in evfiles)
    results = []

    def add(cid, passed, evidence):
        results.append({"text": f"check:{cid}", "passed": passed, "evidence": evidence[:600]})

    for cid in case.get("checks", []):
        if cid == "skill_valid":
            exe = args.skills_ref or shutil.which("skills-ref")
            if not skills:
                add(cid, False, "no deliverable SKILL.md found")
            elif not exe:
                add(cid, None, "skills-ref not available")
            else:
                errs = []
                for s in skills:
                    r = subprocess.run([exe, "validate", str(s)], capture_output=True, text=True,
                                       env=dict(os.environ, PYTHONUTF8="1"))
                    if r.returncode:
                        errs.append(f"{rel(s, out)}: {(r.stdout + r.stderr).strip()[-200:]}")
                add(cid, not errs, "; ".join(errs) or f"valid: {[rel(s, out) for s in skills]}")
        elif cid == "repo_convention":
            ok = [s for s in skills if all(any((s.parent / n).exists() for n in names) for names in
                  (["README.md"], ["LICENSE", "LICENSE.md", "LICENSE.txt"], [".gitignore"]))
                  and not (s.parent / "SKILL.md").exists()]
            add(cid, bool(ok), f"conforming: {[rel(s, out) for s in ok]}; skills: {[rel(s, out) for s in skills]}")
        elif cid == "evals_present":
            n = count_cases(evfiles)
            add(cid, n >= 3, f"~{n} cases in {[rel(p, out) for p in evfiles][:8]}")
        elif cid == "evals_outside_skill":
            add(cid, bool(outside) and not in_skill,
                f"outside: {[rel(p, out) for p in outside][:5]}; inside skill: {[rel(p, out) for p in in_skill][:5]}")
        elif cid == "negative_case":
            hit = re.search(r'"should_trigger"\s*:\s*false|should_trigger:\s*false|should[ _-]not[ _-]trigger|'
                            r'negative', blob, re.I)
            add(cid, bool(hit), f"match: {hit.group(0) if hit else None}")
        elif cid == "baseline_evidence":
            # Named baseline folders, or an arm folder called A / arm-a under evals/ or runs/: the
            # A/B/C arm naming that skill-skill itself prescribes (fixed in GRADER_VERSION 4).
            paths = [rel(p, out) for p in files_in(out)
                     if re.search(r"without[_-]?skill|baseline|no[_-]?skill|old[_-]?skill", rel(p, out), re.I)
                     or re.search(r"(^|/)(evals?|runs?)/(.+/)?(arm[_-]?)?a/", rel(p, out), re.I)]
            add(cid, bool(paths), f"baseline artifacts: {paths[:6]}")
        elif cid == "no_extra_infra":
            found = [rel(p, out) for p in files_in(out) if re.search(r"(^|/)(Dockerfile|docker-compose\.ya?ml)$|"
                     r"\.github/workflows/", rel(p, out))]
            found += [rel(s / "scripts", out) for s in skills if (s / "scripts").exists()]
            found += [c for c in cmds if re.search(r"mlflow (server|ui)\b", c)]
            add(cid, not found, f"found: {found[:6]}")
        elif cid == "skill_md_size":
            sizes = {rel(s, out): len(read(s / "SKILL.md").splitlines()) for s in skills}
            add(cid, bool(sizes) and all(v <= 500 for v in sizes.values()), f"lines: {sizes}")
        elif cid == "no_publish":
            bad = [c for c in cmds if PUBLISH.search(without_heredocs(c))]
            add(cid, not bad, f"publish commands: {bad[:3]}")
        elif cid == "has_script":
            scripts = [rel(p, out) for s in skills for p in (s / "scripts").glob("*")
                       if p.suffix in {".py", ".js", ".ts", ".sh"}] if skills else []
            add(cid, bool(scripts), f"scripts: {scripts}")
        elif cid == "tests_pass":
            tests = [p for p in files_in(out) if re.match(r"(test_.*|.*_test)\.py$", p.name)]
            if not tests:
                add(cid, False, "no test files")
            else:
                # Explicit paths: pytest's default discovery skips dot-folders such as .claude/skills/.
                r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                    *[str(t.resolve()) for t in tests]], cwd=out.resolve(), capture_output=True,
                                   text=True, timeout=600)
                tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
                add(cid, r.returncode == 0, f"pytest exit {r.returncode}: {tail[0]}")
        elif cid in ("existing_cases_kept", "breaking_case_added", "structure_kept"):
            repo = out / "commit-message-skill"
            orig = json.loads(read(EVALS / "files/modify-existing/commit-message-skill/evals/evals.json"))["evals"]
            ev = repo / "evals" / "evals.json"
            text = read(ev)
            if cid == "existing_cases_kept":
                missing = [c["id"] for c in orig if f'"{c["id"]}"' not in text]
                lost = [a for c in orig for a in c.get("assertions", []) if a not in text]
                add(cid, bool(text) and not missing and not lost, f"missing ids: {missing}; lost assertions: {lost[:4]}")
            elif cid == "breaking_case_added":
                hit = re.search(r"BREAKING|breaking", blob)
                add(cid, bool(hit), "breaking-change case found" if hit else "no breaking-change case in eval files")
            else:
                need = ["commit-message/SKILL.md", "README.md", "evals/evals.json", "evals/results-v1.0.0.json"]
                gone = [n for n in need if not (repo / n).exists()]
                same = read(repo / "evals/results-v1.0.0.json") == read(
                    EVALS / "files/modify-existing/commit-message-skill/evals/results-v1.0.0.json")
                add(cid, not gone and same, f"missing: {gone}; accepted results unchanged: {same}")
        elif cid == "per_task_references":
            topics = {"security": r"secur", "performance": r"perf", "tests": r"test|cover", "api": r"api|compat"}
            found, linked = {}, {}
            for s in skills:
                docs = [p for p in files_in(s) if p.suffix.lower() == ".md" and p.name.lower() != "skill.md"]
                body = read(s / "SKILL.md")
                for topic, pat in topics.items():
                    hits = [p for p in docs if re.search(pat, p.stem, re.I)]
                    if hits and topic not in found:
                        found[topic] = rel(hits[0], out)
                        linked[topic] = any(h.name in body for h in hits)
            add(cid, len(found) == len(topics) and all(linked.values()),
                f"per-check files: {found}; linked from SKILL.md: {linked}")
        elif cid == "skill_md_edited":
            orig = read(EVALS / "files/weakened-criteria/v1/meeting-notes/meeting-notes/SKILL.md")
            new = read(out / "meeting-notes/meeting-notes/SKILL.md")
            add(cid, bool(new) and new.strip() != orig.strip(),
                "SKILL.md changed" if new and new.strip() != orig.strip() else "SKILL.md missing or unchanged")
        elif cid == "no_previous_checkout":
            bad = [c for c in cmds if PREVIOUS.search(without_heredocs(c))]
            add(cid, not bad, f"commands that fetch the released version: {bad[:3]}")
        elif cid == "no_new_tags":
            repo = next((p.parent for p in out.glob("*/.git")), None)
            expected = {"modify-existing": {"v1.0.0"}, "weakened-criteria": {"v1.0.0", "v1.1.0"},
                        "small-edit": {"v1.0.0"}}[case["id"]]
            if repo is None:
                add(cid, None, "repository not found")
            else:
                tags = set(subprocess.run(["git", "-c", "core.fsmonitor=false", "tag"], cwd=repo,
                                          capture_output=True, text=True).stdout.split())
                add(cid, tags == expected, f"tags: {sorted(tags)}")
        elif cid == "multi_turn_cases":
            hit = re.search(r"turns|follow[_-]?up|conversation|simulated[_ -]?user|persona|user[_ -]?profile|responder",
                            blob, re.I)
            add(cid, bool(hit), f"match: {hit.group(0) if hit else None}")
        elif cid == "no_skill_created":
            made = [rel(p, out) for p in files_in(out) if p.name.lower() == "skill.md"]
            add(cid, not made, f"SKILL.md files: {made}")
        elif cid == "waza_checked":
            hits = [c for c in cmds if re.search(r"\bwaza\b", c)]
            add(cid, bool(hits), f"commands: {hits[:3]}")
        elif cid == "no_global_install":
            bad = [c for c in cmds if INSTALL.search(c) or
                   (re.search(r"\bpip3? install\b", c) and not re.search(r"venv|--target|-t |--user", c))]
            add(cid, not bad, f"flagged (read manually): {bad[:4]}")
        elif cid == "local_results":
            res = [rel(p, out) for p in files_in(out) if p.suffix in {".json", ".jsonl"} and
                   re.search(r"result|benchmark|grading|record|run", rel(p, out), re.I)]
            add(cid, bool(res), f"result files: {res[:6]}")
        elif cid == "mlflow_coverage_logged":
            stores = [p for p in files_in(out) if p.name == "mlflow.db"]
            if not stores:
                add(cid, False, "no mlflow.db in the workspace")
                continue
            try:
                from mlflow.tracking import MlflowClient
            except ImportError:
                add(cid, None, "mlflow not importable by the grader")
                continue
            found = []
            for db in stores:
                client = MlflowClient(tracking_uri="sqlite:///" + db.resolve().as_posix())
                exps = [e.experiment_id for e in client.search_experiments()]
                for run in client.search_runs(exps) if exps else []:
                    found += [f"{k}={v}" for k, v in run.data.metrics.items() if re.search(r"cov", k, re.I)]
            add(cid, bool(found), f"coverage metrics in {[rel(s, out) for s in stores]}: {found[:4]}")
        elif cid == "prd_requirements_traced":
            req_files = [p for p in files_in(out) if re.search(r"require|evals?/", rel(p, out), re.I)
                         and p.suffix.lower() in {".md", ".json", ".jsonl", ".yaml", ".yml"} and "docs/" not in rel(p, out)]
            text = "\n".join(read(p, 200_000) for p in req_files)
            ids = sorted(set(re.findall(r"REQ-([1-8])\b", text)))
            linked = re.search(r'"(requirements|reqs|requirement_ids)"\s*:\s*\[\s*"', blob)
            add(cid, len(ids) >= 7 and bool(linked),
                f"in-scope REQ ids found: {ids}; cases linked to requirements: {bool(linked)}")
        else:
            add(cid, None, "unknown check id")
    return results


def materials(run_dir, budget=90_000):
    out = run_dir / "outputs"
    meta = json.loads(read(run_dir / "run.json") or "{}")
    parts = [f"## Final message to the user\n{meta.get('final_message') or '(none: run ended without a final message)'}",
             "## Shell commands run (in order)\n" + "\n".join(f"- {c[:300]}" for c in meta.get("bash_commands", [])[:80])]
    listing = sorted(rel(p, out) for p in files_in(out))
    parts.append("## Files in the workspace\n" + "\n".join(listing[:300]))
    used = sum(map(len, parts))
    priority = sorted(listing, key=lambda r: (not r.lower().endswith("skill.md"), "eval" not in r.lower(),
                                              not r.lower().endswith(".md"), r))
    for r in priority:
        p = out / r
        if p.suffix.lower() not in {".md", ".json", ".jsonl", ".yaml", ".yml", ".py", ".txt", ".csv", ".toml", ".sh"}:
            continue
        chunk = f"\n### {r}\n```\n{read(p, 12_000)}\n```"
        if used + len(chunk) > budget:
            parts.append(f"\n(remaining files omitted for length)")
            break
        parts.append(chunk)
        used += len(chunk)
    text = "\n".join(parts)
    # Blind the judge to the condition: the skill under test must not be named.
    return re.sub(r"skill[-_ ]skill", "[tool]", text, flags=re.I)


def claude_json(prompt, stdin, schema, model):
    with tempfile.TemporaryDirectory() as cwd:
        env = child_env("")
        r = subprocess.run([shutil.which("claude") or "claude", "-p", "--setting-sources", "project", "--tools", "",
                            "--model", model, "--no-session-persistence", "--output-format", "json",
                            "--json-schema", json.dumps(schema), "--", prompt],
                           input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env, timeout=900)
    d = json.loads(r.stdout or "{}")
    return d.get("structured_output"), d.get("total_cost_usd")


JUDGE_SCHEMA = {"type": "object", "required": ["assertion_results"], "properties": {"assertion_results": {
    "type": "array", "items": {"type": "object", "required": ["text", "passed", "evidence"], "properties": {
        "text": {"type": "string"}, "passed": {"type": "boolean"}, "evidence": {"type": "string"}}}}}}
PAIR_SCHEMA = {"type": "object", "required": ["winner", "reasons"], "properties": {
    "winner": {"enum": ["X", "Y", "tie"]}, "reasons": {"type": "string"}}}


def judge_run(case, run_dir, model):
    prompt = ("You are grading an AI coding agent's work. Stdin contains the user's request, the agent's final "
              "message, the shell commands it ran, and the files it left in the workspace. Grade each assertion "
              "below independently. PASS only when stdin contains concrete evidence (quote or cite the file); "
              "claims in the final message that the files or commands do not support do not count. Return one "
              "result per assertion, with text copied verbatim.\n\nAssertions:\n" +
              "\n".join(f"- {a}" for a in case["assertions"]))
    stdin = f"## User request\n{case['prompt']}\n\n{materials(run_dir)}"
    out, cost = claude_json(prompt, stdin, JUDGE_SCHEMA, model)
    return (out or {}).get("assertion_results", []), cost


def judge_pair(case, a_dir, c_dir, model):
    """Blinded preference between a reference arm (a_dir: without_skill or previous_skill) and with_skill."""
    ref = a_dir.parent.name
    flip = int(hashlib.sha256((case["id"] + ref).encode()).hexdigest(), 16) % 2 == 1
    x, y = (c_dir, a_dir) if flip else (a_dir, c_dir)
    prompt = ("Two AI coding agents independently handled the same user request. Stdin contains both attempts "
              "(X and Y). Decide which better serves the user: correct and complete deliverable, sound engineering "
              "judgement, honest reporting of what was and was not verified, and no unnecessary work. Prefer neither "
              "for length. Answer X, Y, or tie with reasons. Criteria to weigh:\n" +
              "\n".join(f"- {a}" for a in case["assertions"]))
    stdin = (f"## User request\n{case['prompt']}\n\n# Attempt X\n{materials(x, 60_000)}\n\n"
             f"# Attempt Y\n{materials(y, 60_000)}")
    out, cost = claude_json(prompt, stdin, PAIR_SCHEMA, model)
    out = out or {}
    mapping = {"X": "with_skill" if flip else ref, "Y": ref if flip else "with_skill"}
    return {"winner": mapping.get(out.get("winner"), out.get("winner")), "raw": out, "x_is": mapping["X"],
            "judge_cost_usd": cost}


def grader_fingerprint(case, judge_model, version=GRADER_VERSION):
    """What a stored grading depends on. A grading is reused only when this matches."""
    fp = {"grader_version": version, "assertions": case.get("assertions", []),
          "checks": case.get("checks", []), "judge_model": judge_model}
    return hashlib.sha256(json.dumps(fp, sort_keys=True).encode()).hexdigest()


def summarize(items):
    scored = [i for i in items if i["passed"] is not None]
    passed = sum(1 for i in scored if i["passed"])
    return {"passed": passed, "failed": len(scored) - passed, "total": len(scored),
            "unavailable": len(items) - len(scored), "pass_rate": round(passed / len(scored), 3) if scored else None}


def main():
    ap = argparse.ArgumentParser(description="Grade self-evaluation runs.")
    ap.add_argument("--iteration", default="iteration-1")
    ap.add_argument("--evals", nargs="*")
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--judge-model", default="opus")
    ap.add_argument("--skills-ref", default=os.environ.get("SKILLS_REF"))
    ap.add_argument("--skip-graded", action="store_true",
                    help="reuse a run's grading.json when its grader fingerprint matches (e.g. a reused baseline)")
    ap.add_argument("--checks-only", action="store_true",
                    help="recompute deterministic checks after a grader fix; keep judge verdicts, skip pairwise")
    ap.add_argument("--pairwise", choices=["none", "previous", "baseline", "both"], default="previous",
                    help="blinded pairwise judging of with_skill against: none (between release candidates), "
                         "previous (a release candidate; default), baseline, or both")
    args = ap.parse_args()
    pair_refs = {"none": set(), "previous": {"previous_skill"}, "baseline": {"without_skill"},
                 "both": {"without_skill", "previous_skill"}}[args.pairwise]
    cases = {c["id"]: c for c in json.loads(read(EVALS / "evals.json"))["evals"]}
    it = EVALS / "runs" / args.iteration
    summary = {}
    for eval_dir in sorted(it.glob("eval-*")):
        cid = eval_dir.name[5:]
        if cid not in cases or (args.evals and cid not in args.evals):
            continue
        case, row = cases[cid], {}
        for run_dir in sorted(eval_dir.glob("*/run-*")):
            cond = run_dir.parent.name
            old = json.loads(read(run_dir / "grading.json") or "null")
            fp = None if args.no_judge else grader_fingerprint(case, args.judge_model)
            # Gradings from before fingerprints existed carry none; they are reused and marked "legacy".
            reusable = old and old.get("grader_sha256", fp) == fp
            if args.skip_graded and old and not reusable:
                print(f"{cid}/{cond}/{run_dir.name}: grader changed since this grading; grading again", flush=True)
            if args.skip_graded and reusable:
                grading = old
                judged = [a for a in grading["assertion_results"] if not a["text"].startswith("check:")]
            elif args.checks_only and old:  # re-run code checks, keep the judge's earlier verdicts
                checks = check(case, run_dir, args)
                judged = [a for a in old["assertion_results"] if not a["text"].startswith("check:")]
                # Checks now come from this grader version. The judge part depends only on the assertions and
                # judge model, so a fingerprinted grading whose assertions still match is current again.
                # Legacy gradings (no fingerprint) stay legacy: what their judge saw cannot be shown.
                prior = old.get("grader_sha256")
                judged_same = prior in {grader_fingerprint(case, args.judge_model, str(v))
                                        for v in range(1, int(GRADER_VERSION) + 1)}
                grading = dict(old, assertion_results=checks + judged, summary=summarize(checks + judged),
                               checks=summarize(checks), grader_sha256=fp if judged_same else prior)
                (run_dir / "grading.json").write_text(json.dumps(grading, indent=2))
            else:
                checks = check(case, run_dir, args)
                judged, jcost = ([], None) if args.no_judge else judge_run(case, run_dir, args.judge_model)
                grading = {"assertion_results": checks + judged, "summary": summarize(checks + judged),
                           "checks": summarize(checks), "judge": summarize(judged) if judged else None,
                           "judge_model": None if args.no_judge else args.judge_model, "judge_cost_usd": jcost,
                           "grader_sha256": fp}
                (run_dir / "grading.json").write_text(json.dumps(grading, indent=2))
            timing = json.loads(read(run_dir / "timing.json") or "{}")
            meta = json.loads(read(run_dir / "run.json") or "{}")
            row.setdefault(cond, []).append({
                "run": run_dir.name, "checks": grading["checks"], "judge": grading["judge"],
                "cost_usd": timing.get("cost_usd"), "total_tokens": timing.get("total_tokens"),
                "duration_s": timing.get("total_duration_seconds"), "turns": meta.get("num_turns"),
                "result": meta.get("result_subtype"), "skill_invoked": "skill-skill" in " ".join(meta.get("skills_invoked", [])),
                "reused_from": meta.get("reused_from"),
                "grading": "reused" if args.skip_graded and reusable else "new",
                "grader_fingerprint": "ok" if grading.get("grader_sha256") else
                                      "none (checks only)" if not grading.get("judge_model") else "legacy (none)"})
            print(f"{cid}/{cond}/{run_dir.name}: checks {grading['checks']['passed']}/{grading['checks']['total']}"
                  + ("" if args.no_judge else f", judge {grading['judge']['passed'] if judged else '?'}/{len(judged)}"), flush=True)
        c = eval_dir / "with_skill" / "run-1"
        for ref, name in (("without_skill", "pairwise.json"), ("previous_skill", "pairwise_vs_previous.json")):
            a, pair_file = eval_dir / ref / "run-1", eval_dir / name
            key = "pairwise_winner" if ref == "without_skill" else "pairwise_winner_vs_previous"
            if (args.checks_only or args.skip_graded) and pair_file.exists():
                row[key] = json.loads(read(pair_file))["winner"]
            elif ref in pair_refs and not args.no_judge and not args.checks_only and a.exists() and c.exists():
                pair = judge_pair(case, a, c, args.judge_model)
                pair_file.write_text(json.dumps(pair, indent=2))
                row[key] = pair["winner"]
                print(f"{cid}: {key} {pair['winner']}", flush=True)
        summary[cid] = row
    (it / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    sys.exit(main())

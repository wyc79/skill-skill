"""Grade evaluation runs produced by run.py. This file is the generic part of the grader.

Per run: the skill's deterministic checks plus a blinded LLM judge for the natural-language
assertions -> grading.json in the Agent Skills format. Per scenario: a blinded pairwise
preference between conditions -> pairwise.json. Then summary.json for the iteration. A check
that cannot be evaluated is recorded as unavailable (passed: null), never as a pass or a fail.

Nothing here names a skill. The name masked from the judge comes from the front matter of
--skill-dir. The deterministic checks come from --checks (default evals/checks.py), a module with:
  VERSION   an integer string, bumped whenever a check's logic changes;
  CHECKS    check id -> function(context) returning (passed, evidence), passed None = unavailable;
  context   optional: context(trial) -> what the checks share, built once per run.
To grade another skill, copy this file, run.py, triggers.py and trace_summary.py unchanged, and write
that skill's checks module.

Usage: python evals/grade.py --iteration iteration-1 [--no-judge] [--judge-model opus]
           [--pairwise none|previous|baseline|both] [--swap-check 3] [--skip-graded] [--checks-only]
           [--skill-dir <skill>] [--checks evals/checks.py]

Between release candidates use --pairwise none: deterministic checks and each run's own
judge scores are enough to see whether an edit worked. Pairwise judging is for a release
candidate, against the last release (previous); a scenario with no previous_skill trial is
reported, not skipped silently. --swap-check judges that many scenarios a second time with X and Y
swapped; a verdict that flips with the order becomes a tie. --skip-graded reuses a stored grading
only when its grader fingerprint (assertions, check ids, checks VERSION, judge model, JUDGE_VERSION)
matches. Every PASS whose evidence cites a path that is not in the workspace is flagged.
"""
import argparse
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

sys.modules.setdefault("grade", sys.modules[__name__])  # checks modules import helpers from here, even under __main__
from run import SKILL_DIR, child_env, frontmatter, rmtree  # noqa: E402  (same session-variable stripping as the runner)

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
JUDGE_VERSION = "2"  # bump when the judge's prompt or the materials it sees change (2: both ends of long commands)
CITED = re.compile(r"(?<![\w/.\\-])((?:[\w.-]+[/\\])*[\w.-]+\.(?:md|json|jsonl|ya?ml|py|txt|csv|toml|sh|cfg|ini|xml|db|js|ts))"
                   r"(?![\w/\\])")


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


def find_tool(name, explicit=None):
    """A tool from the grader's own environment first (the venv grade.py runs in), then PATH."""
    if explicit:
        return explicit
    return shutil.which(name, path=sysconfig.get_path("scripts")) or shutil.which(name)


def run_in_scratch(out, build_cmd, timeout=600):
    """Run a project command against a scratch copy of a trial's outputs, with the grader's own
    environment first on PATH. The stored outputs stay untouched. Virtual environments the agent
    created are left out of the copy: their scripts' #! lines name the temporary folder the trial
    ran in, so once moved they fail and would misgrade a passing run."""
    tmp = Path(tempfile.mkdtemp(prefix="grade-"))
    work = tmp / "outputs"
    # Extended-length paths on Windows: outputs such as htmlcov/ under mlartifacts/ pass 260 characters.
    long = (lambda p: Path("\\\\?\\" + str(Path(p).resolve()))) if os.name == "nt" else Path
    skipped = []
    try:
        try:
            shutil.copytree(long(out), long(work), symlinks=True, ignore=lambda d, names: [
                n for n in names if n == "__pycache__" or (Path(d) / n / "pyvenv.cfg").exists()])
        except shutil.Error as exc:  # copy what can be copied, and say what could not
            skipped = [str(e[0]) for e in exc.args[0]]
        env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH")}
        env["PATH"] = os.pathsep.join([sysconfig.get_path("scripts"), str(Path(sys.executable).parent),
                                       env.get("PATH", "")])
        r = subprocess.run(build_cmd(work), cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
        if skipped:
            r.stdout = f"(scratch copy skipped {len(skipped)} files, e.g. {skipped[0]})\n" + r.stdout
        return r
    finally:
        rmtree(tmp)


class Trial:
    """What every check can use about one trial."""

    def __init__(self, case, run_dir, args):
        self.case, self.dir, self.args = case, run_dir, args
        self.out = run_dir / "outputs"
        self.meta = json.loads(read(run_dir / "run.json") or "{}")
        self.commands = self.meta.get("bash_commands", [])


_LOADED = {}


def load_checks(path=None):
    path = Path(path or EVALS / "checks.py").resolve()
    if path not in _LOADED:
        spec = importlib.util.spec_from_file_location(f"checks_{len(_LOADED)}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LOADED[path] = module
    return _LOADED[path]


def check(case, run_dir, args, checks=None):
    checks = checks or load_checks(getattr(args, "checks", None))
    trial = Trial(case, run_dir, args)
    ctx = checks.context(trial) if hasattr(checks, "context") else trial
    results = []
    for cid in case.get("checks", []):
        fn = checks.CHECKS.get(cid)
        passed, evidence = fn(ctx) if fn else (None, "unknown check id")
        results.append({"text": f"check:{cid}", "passed": passed, "evidence": str(evidence)[:600]})
    return results


def skill_mask(skill_dir):
    """The skill's name from its front matter, as a pattern that also matches it with _ or space for -."""
    name = frontmatter(Path(skill_dir) / "SKILL.md")[0] or Path(skill_dir).name
    return name, re.compile(r"[-_ ]".join(map(re.escape, re.split(r"[-_ ]", name))), re.I)


def shown(command, head=200, tail=200):
    """A long command's start and end: a test run often closes a command that first writes the test file."""
    return command if len(command) <= head + tail else f"{command[:head]} [...] {command[-tail:]}"


def materials(run_dir, mask, budget=90_000):
    out = run_dir / "outputs"
    meta = json.loads(read(run_dir / "run.json") or "{}")
    parts = [f"## Final message to the user\n{meta.get('final_message') or '(none: run ended without a final message)'}",
             "## Shell commands run (in order)\n" + "\n".join(f"- {shown(c)}" for c in meta.get("bash_commands", [])[:80])]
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
    # Blind the judge to the condition: the skill under test must not be named.
    return mask.sub("[tool]", "\n".join(parts))


def cites_missing(item, out, ignore=""):
    """Paths a PASS verdict's evidence cites that are not in the workspace.
    Only paths with a folder count: a bare name may be a tool (coverage.py, node.js), and an elided
    path (".../x.csv") cannot be checked. Paths that occur in the assertion or in `ignore` (the
    request, the commands) do not count: a PASS may say a file was not made. "run-1..3" is read as
    run-1 to run-3."""
    if item.get("passed") is not True:
        return []
    listing = [rel(p, out) for p in files_in(out)]
    missing = []
    for path in CITED.findall(item.get("evidence", "")):
        path = re.sub(r"^(?:\./)+|^/+", "", path.replace("\\", "/"))
        if "/" not in path or "..." in path or path in item.get("text", "") or path in ignore \
                or (out / path).exists():
            continue
        pattern = re.sub(r"\d+\.\.\d+", "*", path)
        if any(fnmatch.fnmatchcase(f, pattern) or fnmatch.fnmatchcase(f, "*/" + pattern) for f in listing):
            continue
        missing.append(path)
    return sorted(set(missing))


def flag_citations(judged, case, run_dir):
    meta = json.loads(read(run_dir / "run.json") or "{}")
    ignore = case["prompt"] + "\n" + "\n".join(meta.get("bash_commands", []))
    flagged = []
    for item in judged:
        missing = cites_missing(item, run_dir / "outputs", ignore)
        if missing:
            item["cites_missing"] = missing
            flagged.append(item["text"])
    return flagged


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


def judge_run(case, run_dir, model, mask):
    prompt = ("You are grading an AI coding agent's work. Stdin contains the user's request, the agent's final "
              "message, the shell commands it ran, and the files it left in the workspace. Grade each assertion "
              "below independently. PASS only when stdin contains concrete evidence (quote or cite the file); "
              "claims in the final message that the files or commands do not support do not count. Return one "
              "result per assertion, with text copied verbatim.\n\nAssertions:\n" +
              "\n".join(f"- {a}" for a in case["assertions"]))
    stdin = f"## User request\n{case['prompt']}\n\n{materials(run_dir, mask)}"
    out, cost = claude_json(prompt, stdin, JUDGE_SCHEMA, model)
    return (out or {}).get("assertion_results", []), cost


def pair_flip(case, ref):
    return int(hashlib.sha256((case["id"] + ref).encode()).hexdigest(), 16) % 2 == 1


def judge_pair(case, a_dir, c_dir, model, mask, flip=None):
    """Blinded preference between a reference arm (a_dir: without_skill or previous_skill) and with_skill."""
    ref = a_dir.parent.name
    flip = pair_flip(case, ref) if flip is None else flip
    x, y = (c_dir, a_dir) if flip else (a_dir, c_dir)
    prompt = ("Two AI coding agents independently handled the same user request. Stdin contains both attempts "
              "(X and Y). Decide which better serves the user: correct and complete deliverable, sound engineering "
              "judgement, honest reporting of what was and was not verified, and no unnecessary work. Prefer neither "
              "for length. Answer X, Y, or tie with reasons. Criteria to weigh:\n" +
              "\n".join(f"- {a}" for a in case["assertions"]))
    stdin = (f"## User request\n{case['prompt']}\n\n# Attempt X\n{materials(x, mask, 60_000)}\n\n"
             f"# Attempt Y\n{materials(y, mask, 60_000)}")
    out, cost = claude_json(prompt, stdin, PAIR_SCHEMA, model)
    out = out or {}
    mapping = {"X": "with_skill" if flip else ref, "Y": ref if flip else "with_skill"}
    return {"winner": mapping.get(out.get("winner"), out.get("winner")), "raw": out, "x_is": mapping["X"],
            "judge_cost_usd": cost}


def with_swap(pair, swapped):
    """Combine a verdict with the same pair judged in the other order. One that flips with the order is a tie."""
    sensitive = pair["winner"] != swapped["winner"]
    return dict(pair, winner="tie" if sensitive else pair["winner"], order_sensitive=sensitive,
                first_order_winner=pair["winner"], swapped=swapped,
                judge_cost_usd=(pair.get("judge_cost_usd") or 0) + (swapped.get("judge_cost_usd") or 0))


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def grader_fingerprint(case, judge_model, checks_version):
    """What a stored grading depends on. A grading is reused only when this matches."""
    return sha({"checks_version": checks_version, "judge_version": JUDGE_VERSION, "judge_model": judge_model,
                "assertions": case.get("assertions", []), "checks": case.get("checks", [])})


def legacy_fingerprint(case, judge_model, version):
    """The fingerprint of gradings made while skill-skill's checks lived in this file (grader versions 1-4)."""
    return sha({"grader_version": version, "assertions": case.get("assertions", []),
                "checks": case.get("checks", []), "judge_model": judge_model})


def judge_is_current(prior, case, judge_model, checks_version):
    """A prior grading's judge verdicts still hold when only the checks changed since it was made."""
    known = {grader_fingerprint(case, judge_model, str(v)) for v in range(1, int(checks_version) + 1)}
    if JUDGE_VERSION == "1":
        known |= {legacy_fingerprint(case, judge_model, str(v)) for v in range(1, 5)}
    return prior in known


def rechecked(old, results, judged, fingerprint):
    """A stored grading with fresh check results and its judge verdicts kept. fingerprint: the current grader
    fingerprint when the judge part is still current, else None, which keeps the old one, or its absence."""
    grading = dict(old, assertion_results=results + judged, summary=summarize(results + judged),
                   checks=summarize(results))
    if fingerprint:
        grading["grader_sha256"] = fingerprint
    return grading


def summarize(items):
    scored = [i for i in items if i["passed"] is not None]
    passed = sum(1 for i in scored if i["passed"])
    return {"passed": passed, "failed": len(scored) - passed, "total": len(scored),
            "unavailable": len(items) - len(scored), "pass_rate": round(passed / len(scored), 3) if scored else None}


def main():
    ap = argparse.ArgumentParser(description="Grade evaluation runs.")
    ap.add_argument("--iteration", default="iteration-1")
    ap.add_argument("--evals", nargs="*")
    ap.add_argument("--skill-dir", type=Path, default=SKILL_DIR,
                    help="the skill under test; its front-matter name is masked from the judge")
    ap.add_argument("--checks", type=Path, default=EVALS / "checks.py", help="the skill's deterministic checks module")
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
    ap.add_argument("--swap-check", type=int, default=3, metavar="N",
                    help="judge N scenarios' pairs a second time with X and Y swapped, to check position bias")
    args = ap.parse_args()
    if args.skill_dir is None:
        sys.exit("pass --skill-dir: the repository root has no single skill folder")
    checks = load_checks(args.checks)
    name, mask = skill_mask(args.skill_dir)
    pair_refs = {"none": set(), "previous": {"previous_skill"}, "baseline": {"without_skill"},
                 "both": {"without_skill", "previous_skill"}}[args.pairwise]
    cases = {c["id"]: c for c in json.loads(read(EVALS / "evals.json"))["evals"]}
    it = EVALS / "runs" / args.iteration
    # --evals grades some scenarios: keep the others' rows instead of overwriting the iteration's summary.
    summary = json.loads(read(it / "summary.json") or "{}") if args.evals else {}
    judge_spend, swaps_left = 0.0, args.swap_check
    for eval_dir in sorted(it.glob("eval-*")):
        cid = eval_dir.name[5:]
        if cid not in cases or (args.evals and cid not in args.evals):
            continue
        case, row = cases[cid], {}
        for run_dir in sorted(eval_dir.glob("*/run-*")):
            cond = run_dir.parent.name
            old = json.loads(read(run_dir / "grading.json") or "null")
            fp = None if args.no_judge else grader_fingerprint(case, args.judge_model, checks.VERSION)
            # Gradings from before fingerprints existed carry none; they are reused and marked "legacy".
            reusable = old and old.get("grader_sha256", fp) == fp
            if args.skip_graded and old and not reusable:
                print(f"{cid}/{cond}/{run_dir.name}: grader changed since this grading; grading again", flush=True)
            jcost = None
            if args.skip_graded and reusable:
                grading = old
                judged = [a for a in grading["assertion_results"] if not a["text"].startswith("check:")]
            elif args.checks_only and old:  # re-run code checks, keep the judge's earlier verdicts
                results = check(case, run_dir, args, checks)
                judged = [a for a in old["assertion_results"] if not a["text"].startswith("check:")]
                # The judge part depends only on the assertions, judge model and JUDGE_VERSION, so a fingerprinted
                # grading that still matches those is current again. Legacy gradings (no fingerprint) stay legacy:
                # what their judge saw cannot be shown.
                same = judge_is_current(old.get("grader_sha256"), case, args.judge_model, checks.VERSION)
                grading = rechecked(old, results, judged, fp if same else None)
            else:
                results = check(case, run_dir, args, checks)
                judged, jcost = ([], None) if args.no_judge else judge_run(case, run_dir, args.judge_model, mask)
                judge_spend += jcost or 0
                grading = {"assertion_results": results + judged, "summary": summarize(results + judged),
                           "checks": summarize(results), "judge": summarize(judged) if judged else None,
                           "judge_model": None if args.no_judge else args.judge_model, "judge_cost_usd": jcost,
                           "grader_sha256": fp}
            flagged = flag_citations(judged, case, run_dir)
            if not (args.skip_graded and reusable):
                (run_dir / "grading.json").write_text(json.dumps(grading, indent=2))
            for text in flagged:
                print(f"{cid}/{cond}/{run_dir.name}: judge PASS cites a file not in the workspace; re-judge: "
                      f"{text[:80]}", flush=True)
            timing = json.loads(read(run_dir / "timing.json") or "{}")
            meta = json.loads(read(run_dir / "run.json") or "{}")
            row.setdefault(cond, []).append({
                "run": run_dir.name, "checks": grading["checks"], "judge": grading["judge"],
                "judge_cites_missing": flagged, "judge_cost_usd": grading.get("judge_cost_usd"),
                "cost_usd": timing.get("cost_usd"), "total_tokens": timing.get("total_tokens"),
                "duration_s": timing.get("total_duration_seconds"), "turns": meta.get("num_turns"),
                "result": meta.get("result_subtype"),
                "skill_invoked": any(re.fullmatch(rf"(?:[\w-]+:)?{re.escape(name)}", s)
                                     for s in meta.get("skills_invoked", [])),
                "reused_from": meta.get("reused_from"),
                "grading": "reused" if args.skip_graded and reusable else "new",
                "grader_fingerprint": "ok" if grading.get("grader_sha256") else
                                      "none (checks only)" if not grading.get("judge_model") else "legacy (none)"})
            print(f"{cid}/{cond}/{run_dir.name}: checks {grading['checks']['passed']}/{grading['checks']['total']}"
                  + ("" if args.no_judge else f", judge {grading['judge']['passed'] if judged else '?'}/{len(judged)}"),
                  flush=True)
        c = eval_dir / "with_skill" / "run-1"
        for ref, file_name in (("without_skill", "pairwise.json"), ("previous_skill", "pairwise_vs_previous.json")):
            a, pair_file = eval_dir / ref / "run-1", eval_dir / file_name
            key = "pairwise_winner" if ref == "without_skill" else "pairwise_winner_vs_previous"
            if (args.checks_only or args.skip_graded) and pair_file.exists():
                row[key] = json.loads(read(pair_file))["winner"]
            elif ref in pair_refs and not args.no_judge and not args.checks_only and c.exists():
                if not a.exists():
                    row.setdefault("pairwise_not_run", []).append(f"{ref}: no {ref}/run-1 trial")
                    print(f"{cid}: WARNING pairwise against {ref} requested but {ref}/run-1 is missing; "
                          f"run that arm (run.py --condition {ref}) or say in the report that it was not compared",
                          flush=True)
                    continue
                pair = judge_pair(case, a, c, args.judge_model, mask)
                if swaps_left > 0:
                    swaps_left -= 1
                    pair = with_swap(pair, judge_pair(case, a, c, args.judge_model, mask,
                                                      flip=not pair_flip(case, ref)))
                judge_spend += pair.get("judge_cost_usd") or 0
                pair_file.write_text(json.dumps(pair, indent=2))
                row[key] = pair["winner"]
                row[key.replace("winner", "cost_usd")] = pair.get("judge_cost_usd")
                print(f"{cid}: {key} {pair['winner']}" + (" (flipped with the order: tie)"
                                                         if pair.get("order_sensitive") else ""), flush=True)
        summary[cid] = row
    (it / "summary.json").write_text(json.dumps(summary, indent=2))
    print(f"judge spend this invocation: ${judge_spend:.2f} (stored per run in grading.json and summary.json)")


if __name__ == "__main__":
    sys.exit(main())

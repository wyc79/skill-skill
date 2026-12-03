"""Run a skill's eval scenarios (evals/evals.json) with Claude Code, with or without the skill.

Each trial is a fresh `claude -p` session in a new temporary workspace outside this
repository. `--setting-sources project` hides user-level skills, plugins, hooks and
settings, so the only difference between conditions is whether the workspace has
`.claude/skills/<skill>/`. The skill is --skill-dir, by default the one folder at the
repository root that holds a SKILL.md. Results use the skill-creator workspace layout so its
aggregate_benchmark.py and eval-viewer can read them:

  evals/runs/<iteration>/eval-<id>/<with_skill|without_skill>/run-<n>/
      outputs/  trace.jsonl  timing.json  run.json  eval_metadata.json

Each trial records a fingerprint: case prompt, setup and fixtures, skill content hash (none
for the baseline), model, Claude Code version, budget and runner version. With
--reuse-from, a trial whose fingerprint matches a stored trial is copied from it instead
of run again (run.json gets "reused_from"). The arm name is not part of the fingerprint, so
the with_skill trials of a released version serve as the previous_skill trials of the next.
After a Claude Code upgrade, --reuse-across-runtime lets the user choose to reuse trials from
the older version anyway (run.json gets "reused_across_runtime"); re-run any case that
regresses. A different model never matches.

Why not an existing runner: Waza drives only the Copilot SDK (no Claude Code engine);
`claude plugin eval` refuses to grant Bash on native Windows (no sandbox backend);
skill-creator's run_eval.py breaks on Windows (select() on pipes). See README.md.
"""
import argparse
import hashlib
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
# The one skill folder at the repository root, if there is exactly one; otherwise pass --skill-dir.
_SKILLS = [p for p in sorted(ROOT.iterdir()) if (p / "SKILL.md").is_file()]
SKILL_DIR = _SKILLS[0] if len(_SKILLS) == 1 else None
# eval_record.py ships with skill-skill (skill-skill/scripts/). In another repository, copy it next to these scripts.
sys.path.insert(0, str(next((d for d in (EVALS, ROOT / "skill-skill" / "scripts") if (d / "eval_record.py").exists()),
                            EVALS)))
from eval_record import content_hash, frontmatter, git_identity  # noqa: E402,F401  (frontmatter: used by grade.py)

SYSTEM_NOTE = (
    "You are running non-interactively: the user cannot answer questions during this "
    "session. Make reasonable assumptions, state them, and complete the task. Nested "
    "`claude` CLI processes are disabled in this environment; use subagents if you need "
    "a separate agent context."
)
RUNNER_VERSION = "2"  # bump when the claude command line or the workspace preparation changes
NEXT_REPORT = "\n\n[Next message to the user, sent later in the same session]\n\n"


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def tree_hash(path):
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(path).as_posix().encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))  # same hash whatever the checkout's line endings
    return h.hexdigest()


def fixture_dirs(setup):
    return sorted({m.rstrip("/.") for m in re.findall(r"\$FIXTURES/([^\"'\s]+)", setup or "")})


def runtime_version(text):
    m = re.search(r"\d+\.\d+\.\d+", text or "")
    return m.group(0) if m else None


def fingerprint(case, skill_sha256, model, runtime, budget):
    """Everything a trial's outcome depends on. Trials with equal fingerprints are interchangeable."""
    return {"case": {k: case.get(k) for k in ("prompt", "setup", "files")},
            "fixtures": {d: tree_hash(EVALS / "files" / d) for d in fixture_dirs(case.get("setup"))},
            "skill_sha256": skill_sha256, "model": model, "runtime": runtime, "budget_usd": budget,
            "runner": RUNNER_VERSION, "system_note": SYSTEM_NOTE}


def match_key(fp, across_runtime=False):
    """Fingerprint hash used for matching. With across_runtime, the runtime version is left out:
    the user has chosen to assume a runtime upgrade did not change behaviour."""
    return sha({k: v for k, v in fp.items() if not (across_runtime and k == "runtime")})


def stored_trials(iterations, exclude, across_runtime=False):
    """Map match key -> finished, error-free trial directories in the given iterations.
    A trial copied into several iterations counts once (same trace), so copies never pose as repeats."""
    index, seen = {}, set()
    for it in iterations:
        for rj in sorted((EVALS / "runs" / it).glob("eval-*/*/run-*/run.json")):
            if exclude in rj.parents:
                continue
            meta = json.loads(rj.read_text(encoding="utf-8"))
            trace = hashlib.sha256((rj.parent / "trace.jsonl").read_bytes()).hexdigest()
            if meta.get("fingerprint") and meta.get("exit_code") == 0 and not meta.get("is_error") \
                    and trace not in seen:
                seen.add(trace)
                index.setdefault(match_key(meta["fingerprint"], across_runtime), []).append(rj.parent)
    return index


def stored_runtime(src):
    return json.loads((src / "run.json").read_text(encoding="utf-8"))["fingerprint"].get("runtime")


def reuse_trial(src, case, condition, run_no, out_root, runtime):
    run_dir = out_root / f"eval-{case['id']}" / condition / f"run-{run_no}"
    if run_dir.exists():
        rmtree(run_dir)
    shutil.copytree(src, run_dir)  # grading.json comes along; grade.py --skip-graded checks its fingerprint
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    meta.update(condition=condition, run=run_no, reused_from=src.relative_to(EVALS / "runs").as_posix())
    if meta["fingerprint"].get("runtime") != runtime:  # reused across a runtime upgrade, by the user's choice
        meta["reused_across_runtime"] = {"ran_on": meta["fingerprint"].get("runtime"), "current": runtime}
    (run_dir / "run.json").write_text(json.dumps(meta, indent=2))
    return f"{case['id']}/{condition}/run-{run_no}: reused {meta['reused_from']}"


def find_bash():
    override = os.environ.get("SKILL_EVAL_BASH")
    if override:
        return override
    git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
    if os.name == "nt" and git_bash.exists():
        return str(git_bash)  # avoid System32\bash.exe, which is WSL
    return shutil.which("bash")


def child_env(prepend_path):
    # Drop the parent session's CLAUDE* variables so each trial is an independent session.
    keep = {"CLAUDE_CODE_GIT_BASH_PATH", "CLAUDE_CONFIG_DIR"}
    env = {k: v for k, v in os.environ.items() if not (k.upper().startswith("CLAUDE") and k.upper() not in keep)}
    if prepend_path:
        env["PATH"] = prepend_path + os.pathsep + env.get("PATH", "")
    return env


def summarize_trace(trace_path):
    """The last result event, but with every non-empty report and the turns of all results: background subagents and
    wakeups add result events, some empty, some a short follow-up after the report, each counting only its own turns.
    The user receives every report, so the judge sees them all."""
    result, tools, bash, skills, version = {}, {}, [], [], None
    reports, turns = [], 0
    for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if msg.get("type") == "system" and msg.get("subtype") == "init" and version is None:
            version = msg.get("claude_code_version")  # the version that actually ran, even if the CLI updates mid-batch
        if msg.get("type") == "result":
            result = msg
            if (msg.get("result") or "").strip():
                reports.append(msg["result"])
            turns += msg.get("num_turns") or 0
        if msg.get("type") != "assistant":
            continue
        for block in msg.get("message", {}).get("content", []) or []:
            if block.get("type") != "tool_use":
                continue
            name = block.get("name", "")
            tools[name] = tools.get(name, 0) + 1
            inp = block.get("input", {}) or {}
            if name in ("Bash", "PowerShell"):
                bash.append(inp.get("command", ""))
            if name == "Skill":
                skills.append(inp.get("skill", ""))
    if result:
        result = dict(result, result=NEXT_REPORT.join(reports) or None, num_turns=turns)
    return result, tools, bash, skills, version


def rmtree(path):
    def make_writable(func, p, _exc):  # git object files are read-only on Windows
        os.chmod(p, 0o700)
        func(p)
    shutil.rmtree(path, onerror=make_writable)


def run_trial(case, condition, run_no, args, out_root, planned_fp):
    run_dir = out_root / f"eval-{case['id']}" / condition / f"run-{run_no}"
    if run_dir.exists():
        rmtree(run_dir)
    run_dir.mkdir(parents=True)
    ws = Path(tempfile.mkdtemp(prefix="skill-eval-"))
    env = child_env(args.prepend_path)
    if case.get("setup"):
        setup_env = dict(env, FIXTURES=str(EVALS / "files"), GIT_AUTHOR_NAME="Eval Fixture",
                         GIT_AUTHOR_EMAIL="fixture@example.invalid", GIT_COMMITTER_NAME="Eval Fixture",
                         GIT_COMMITTER_EMAIL="fixture@example.invalid")
        subprocess.run([find_bash(), "-c", case["setup"]], cwd=ws, env=setup_env, check=True)
    skill_identity = None
    source = {"with_skill": args.skill_dir, "previous_skill": args.previous_skill_dir}.get(condition)
    if source is not None:
        copied = ws / ".claude" / "skills" / args.skill_dir.name  # same installed name in both arms
        shutil.copytree(source, copied)
        # Hash the copy the agent will see, at copy time; the source may change while trials run.
        skill_identity = {"content_sha256": content_hash(copied), "git": git_identity(source)}

    cmd = [shutil.which("claude") or "claude", "-p", "--setting-sources", "project",
           "--permission-mode", "auto", "--model", args.model, "--no-session-persistence",
           "--output-format", "stream-json", "--verbose", "--max-budget-usd", str(args.budget),
           "--append-system-prompt", SYSTEM_NOTE, "--disallowedTools", "Bash(claude:*)",
           "--", case["prompt"]]
    trace = run_dir / "trace.jsonl"
    start = time.time()
    with open(trace, "w", encoding="utf-8") as fh:
        proc = subprocess.run(cmd, cwd=ws, env=env, stdout=fh, stderr=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, timeout=args.timeout)
    wall_ms = int((time.time() - start) * 1000)

    injected = ws / ".claude" / "skills"  # drop only the skill under test, keep anything the agent wrote
    shutil.copytree(ws, run_dir / "outputs", dirs_exist_ok=True,
                    ignore=lambda d, names: [args.skill_dir.name] if Path(d) == injected else [])
    rmtree(ws)

    result, tools, bash, skills, ran_version = summarize_trace(trace)
    # Record what actually ran: the skill copy's hash and the CLI version from the session's init message.
    fp = dict(planned_fp, skill_sha256=(skill_identity or {}).get("content_sha256"),
              runtime=ran_version or planned_fp["runtime"])
    usage = result.get("modelUsage", {}) or {}
    tok = {k: sum(m.get(k, 0) for m in usage.values()) for k in
           ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")}
    (run_dir / "timing.json").write_text(json.dumps({
        "total_tokens": sum(tok.values()) if usage else None,
        # Wall clock: the result's duration_ms leaves out time spent waiting on background subagents.
        "duration_ms": wall_ms,
        "total_duration_seconds": round(wall_ms / 1000, 1),
        "result_duration_ms": result.get("duration_ms"),
        "tokens": tok if usage else None,
        "cost_usd": result.get("total_cost_usd"),
    }, indent=2))
    (run_dir / "eval_metadata.json").write_text(json.dumps(
        {"eval_id": case["id"], "eval_name": case["id"], "prompt": case["prompt"],
         "assertions": case.get("assertions", [])}, indent=2))
    (run_dir / "run.json").write_text(json.dumps({
        "eval_id": case["id"], "condition": condition, "run": run_no, "model_requested": args.model,
        "skill_under_test": skill_identity, "fingerprint": fp, "fingerprint_sha256": sha(fp),
        "evals_json_sha256": hashlib.sha256((EVALS / "evals.json").read_bytes()).hexdigest(),
        "claude_version": subprocess.run([shutil.which("claude") or "claude", "--version"],
                                         capture_output=True, text=True).stdout.strip(),
        "models_used": sorted(usage), "exit_code": proc.returncode,
        "stderr_tail": proc.stderr.decode("utf-8", "replace")[-2000:],
        "result_subtype": result.get("subtype"), "is_error": result.get("is_error"),
        "num_turns": result.get("num_turns"), "budget_usd": args.budget,
        "skills_invoked": skills, "tool_counts": tools, "bash_commands": bash,
        "final_message": result.get("result"),
    }, indent=2))
    return f"{case['id']}/{condition}/run-{run_no}: exit={proc.returncode} {result.get('subtype')} " \
           f"turns={result.get('num_turns')} cost={result.get('total_cost_usd')} skills={skills}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--condition", nargs="+", default=["without_skill", "with_skill"],
                    choices=["without_skill", "previous_skill", "with_skill"])
    ap.add_argument("--evals", nargs="*", help="eval ids (default: all)")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=4.0, help="max USD per trial")
    ap.add_argument("--timeout", type=int, default=3600, help="seconds per trial")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--iteration", default="iteration-1")
    ap.add_argument("--skill-dir", type=Path, default=SKILL_DIR)
    ap.add_argument("--previous-skill-dir", type=Path,
                    help="released version for the previous_skill arm, e.g. from `git archive <tag> <skill folder>`")
    ap.add_argument("--prepend-path", default="", help="directory to put first on PATH (e.g. a real Python)")
    ap.add_argument("--reuse-from", nargs="*", default=[], metavar="ITERATION",
                    help="copy stored trials with a matching fingerprint from these iterations instead of running them")
    ap.add_argument("--reuse-across-runtime", action="store_true",
                    help="also reuse trials that ran on another Claude Code version, assuming the upgrade did not "
                         "change behaviour (re-run cases that regress); model and everything else must still match")
    ap.add_argument("--dry-run", action="store_true", help="print which trials would run or be reused, then stop")
    args = ap.parse_args()
    if args.skill_dir is None:
        sys.exit("pass --skill-dir: the repository root has no single skill folder")

    sources = {"with_skill": args.skill_dir, "previous_skill": args.previous_skill_dir, "without_skill": None}
    if "previous_skill" in args.condition and args.previous_skill_dir is None:
        sys.exit("previous_skill needs --previous-skill-dir")
    skill_sha = {cond: content_hash(sources[cond]) if sources[cond] else None for cond in args.condition}
    runtime = runtime_version(subprocess.run([shutil.which("claude") or "claude", "--version"],
                                             capture_output=True, text=True).stdout)
    cases = json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["evals"]
    if args.evals:
        cases = [c for c in cases if c["id"] in args.evals]
    out_root = EVALS / "runs" / args.iteration
    stored = stored_trials(args.reuse_from, exclude=out_root, across_runtime=args.reuse_across_runtime)

    jobs, reused = [], []
    for c in cases:
        for cond in args.condition:
            fp = fingerprint(c, skill_sha[cond], args.model, runtime, args.budget)
            matches = list(stored.get(match_key(fp, args.reuse_across_runtime), []))
            for n in range(1, args.runs + 1):
                if matches:
                    reused.append((matches.pop(0), c, cond, n))
                else:
                    jobs.append((c, cond, n, fp))
    print(f"{len(jobs)} trials to run, {len(reused)} reused (runtime {runtime}, model {args.model})", flush=True)
    for src, c, cond, n in reused:
        other = stored_runtime(src)
        note = f"  (ran on {other}, assumed equivalent)" if other != runtime else ""
        print(f"  reuse {c['id']}/{cond}/run-{n} <- {src.relative_to(EVALS / 'runs').as_posix()}{note}", flush=True)
    for c, cond, n, _ in jobs:
        print(f"  run   {c['id']}/{cond}/run-{n}", flush=True)
    if args.dry_run:
        return
    for src, c, cond, n in reused:
        reuse_trial(src, c, cond, n, out_root, runtime)
    with cf.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        futures = [pool.submit(run_trial, c, cond, n, args, out_root, fp) for c, cond, n, fp in jobs]
        for f in cf.as_completed(futures):
            try:
                print(f.result(), flush=True)
            except Exception as exc:  # report and keep the other trials going
                print(f"trial failed: {exc!r}", flush=True)


if __name__ == "__main__":
    sys.exit(main())

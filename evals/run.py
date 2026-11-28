"""Run skill-skill's self-evaluation scenarios with Claude Code, with or without the skill.

Each trial is a fresh `claude -p` session in a new temporary workspace outside this
repository. `--setting-sources project` hides user-level skills, plugins, hooks and
settings, so the only difference between conditions is whether the workspace has
`.claude/skills/skill-skill/`. Results use the skill-creator workspace layout so its
aggregate_benchmark.py and eval-viewer can read them:

  evals/runs/<iteration>/eval-<id>/<with_skill|without_skill>/run-<n>/
      outputs/  trace.jsonl  timing.json  run.json  eval_metadata.json

Why not an existing runner: Waza drives only the Copilot SDK (no Claude Code engine);
`claude plugin eval` refuses to grant Bash on native Windows (no sandbox backend);
skill-creator's run_eval.py breaks on Windows (select() on pipes). See README.md.
"""
import argparse
import hashlib
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
SKILL_DIR = ROOT / "skill-skill"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
from eval_record import content_hash, git_identity  # noqa: E402  (reuse the skill's own identity capture)

SYSTEM_NOTE = (
    "You are running non-interactively: the user cannot answer questions during this "
    "session. Make reasonable assumptions, state them, and complete the task. Nested "
    "`claude` CLI processes are disabled in this environment; use subagents if you need "
    "a separate agent context."
)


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
    result, tools, bash, skills = {}, {}, [], []
    for line in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if msg.get("type") == "result":
            result = msg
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
    return result, tools, bash, skills


def rmtree(path):
    def make_writable(func, p, _exc):  # git object files are read-only on Windows
        os.chmod(p, 0o700)
        func(p)
    shutil.rmtree(path, onerror=make_writable)


def run_trial(case, condition, run_no, args, out_root):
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

    result, tools, bash, skills = summarize_trace(trace)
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
        "skill_under_test": skill_identity,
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
                    help="released version for the previous_skill arm, e.g. from `git archive <tag> skill-skill`")
    ap.add_argument("--prepend-path", default="", help="directory to put first on PATH (e.g. a real Python)")
    args = ap.parse_args()

    cases = json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["evals"]
    if args.evals:
        cases = [c for c in cases if c["id"] in args.evals]
    out_root = EVALS / "runs" / args.iteration
    jobs = [(c, cond, n) for c in cases for cond in args.condition for n in range(1, args.runs + 1)]
    with cf.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        futures = [pool.submit(run_trial, c, cond, n, args, out_root) for c, cond, n in jobs]
        for f in cf.as_completed(futures):
            try:
                print(f.result(), flush=True)
            except Exception as exc:  # report and keep the other trials going
                print(f"trial failed: {exc!r}", flush=True)


if __name__ == "__main__":
    sys.exit(main())

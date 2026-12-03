"""Trigger evaluation: how often the skill fires on queries that should, and should not, load it.

Queries come from evals/trigger_queries.json: {"query", "should_trigger", "split"} plus an optional
"fixture", a folder relative to the repository root. A fixture is copied into the workspace as a
one-commit git repository. Give one to every query about existing code or files: in an empty
workspace the agent stops to ask for the code, and the run measures nothing.

Two runners:
  plugin-eval  `claude plugin eval --ablation none`, one generated case per query, graded by a
               `tool_used: Skill` grader. It loads only the skill under test.
  claude-p     one fresh `claude -p --setting-sources project` session per query and run, in a temporary
               workspace holding the query's fixture, the skill and its neighbours in .claude/skills/.
               Each run records whether the skill fired, the index of its first Skill call, the result
               subtype and the cost.
Both give the agent only Skill, Read, Glob and Grep by default (--tools). It can look at the fixture and
load a skill, but it cannot carry out a negative query such as "install the pdf skill" on this machine,
and a run costs cents. --tools default gives it every tool, to watch what it does after choosing.
--runner auto (the default) uses plugin-eval only when no query has a fixture, no neighbours are
installed, and this Claude Code's `plugin eval --help` offers --trust-plugin (2.1.241 rejected it).
Otherwise it uses claude-p, and it falls back to claude-p when plugin eval writes no result.

Neighbours are the other skills installed alongside the skill under test. By default they are the
skill folders in ~/.claude/skills, minus any with the same name as the skill under test.
--neighbors DIR ... chooses them, and --neighbors none measures the skill alone.

Top-ups: after the runs, any query that missed, changed result since the last stored summary, or
matches --target gets more runs, up to --confirm-runs in total (default 5; 0 turns this off). A
targeted query once looked fixed at 1/1 and was really 1/4.

Usage: python evals/triggers.py [--runs 3] [--model sonnet] [--split dev|holdout] [--only SUBSTR ...]
           [--target SUBSTR ...] [--confirm-runs 5] [--runner auto|plugin-eval|claude-p]
           [--neighbors DIR ... | none] [--budget 0.5] [--keep-traces] [--parallel 4]
           [--skill-dir <skill>] [--queries evals/trigger_queries.json]
Writes evals/runs/triggers/<UTC time>/summary.json, plus traces/ with --keep-traces (claude-p only).
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from run import SKILL_DIR, child_env, content_hash, frontmatter, rmtree, tree_hash
from trace_summary import skill_matches, summarize

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "evals" / "runs"
FIXTURE_GIT_ENV = {"GIT_AUTHOR_NAME": "Eval Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                   "GIT_COMMITTER_NAME": "Eval Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}


def skill_name(skill_dir):
    return frontmatter(Path(skill_dir) / "SKILL.md")[0] or Path(skill_dir).name


def default_neighbors(skill_dir, home=None):
    """The user's own installed skills: what the skill competes with outside the eval."""
    base = Path(home or Path.home()) / ".claude" / "skills"
    return [p for p in sorted(base.iterdir()) if (p / "SKILL.md").is_file()] if base.is_dir() else []


def usable_neighbors(candidates, skill_dir):
    name = skill_name(skill_dir)
    return [p for p in candidates if p.resolve() != Path(skill_dir).resolve()
            and skill_name(p) != name and p.name != Path(skill_dir).name]


def new_run_dir(base, stamp):
    """A fresh folder named by the time; two runs started in the same second get <time>-2, <time>-3..."""
    for n in range(1, 1000):
        out = base / (stamp if n == 1 else f"{stamp}-{n}")
        try:
            out.mkdir(parents=True)
            return out
        except FileExistsError:
            continue
    raise RuntimeError(f"no free run folder for {stamp} in {base}")


def select(queries, split=None, only=None):
    only = [s.lower() for s in only or []]
    return [q for q in queries if (not split or q["split"] == split)
            and (not only or any(s in q["query"].lower() for s in only))]


def prepare_workspace(ws, fixture, skill_dir, neighbors):
    """The fixture as a one-commit git repository, then the skill and its neighbours in .claude/skills/."""
    ws = Path(ws)
    if fixture:
        shutil.copytree(ROOT / fixture, ws, dirs_exist_ok=True)
        env = dict(os.environ, **FIXTURE_GIT_ENV)
        for cmd in (["init", "-q"], ["add", "-A"], ["-c", "commit.gpgsign=false", "commit", "-qm", "fixture"]):
            subprocess.run(["git", *cmd], cwd=ws, env=env, check=True, capture_output=True)
    skills = ws / ".claude" / "skills"
    for src in [Path(skill_dir), *neighbors]:
        shutil.copytree(src, skills / src.name)
    return ws


def plugin_eval_supported(claude):
    try:
        h = subprocess.run([claude, "plugin", "eval", "--help"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return h.returncode == 0 and "--trust-plugin" in h.stdout + h.stderr


def choose_runner(requested, queries, neighbors, supported):
    """supported: a callable, so the help text is read only when it decides the choice."""
    if requested != "auto":
        return requested
    if any(q.get("fixture") for q in queries) or neighbors or not supported():
        return "claude-p"
    return "plugin-eval"


class ClaudeP:
    def __init__(self, args, skill_dir, name, neighbors, out_dir):
        self.args, self.skill_dir, self.name, self.neighbors = args, skill_dir, name, neighbors
        self.claude = shutil.which("claude") or "claude"
        self.traces = out_dir / "traces"
        self.spent, self.lock, self.started = 0.0, threading.Lock(), {}

    def one(self, qi, q, run_no):
        with self.lock:
            if self.spent >= self.args.max_cost_usd:
                return {"skipped": "cost ceiling reached"}
        ws = Path(tempfile.mkdtemp(prefix="trigger-"))
        try:
            prepare_workspace(ws, q.get("fixture"), self.skill_dir, self.neighbors)
            cmd = [self.claude, "-p", "--setting-sources", "project", "--model", self.args.model,
                   "--permission-mode", "auto", "--no-session-persistence", "--output-format", "stream-json",
                   "--verbose", "--max-budget-usd", str(self.args.budget), "--disallowedTools", "Bash(claude:*)",
                   "--tools", self.args.tools, "--", q["query"]]
            proc = subprocess.run(cmd, cwd=ws, env=child_env(""), capture_output=True, stdin=subprocess.DEVNULL,
                                  timeout=self.args.timeout)
        finally:
            rmtree(ws)
        text = proc.stdout.decode("utf-8", "replace")
        if self.args.keep_traces:
            self.traces.mkdir(parents=True, exist_ok=True)
            (self.traces / f"q{qi:02d}-run{run_no}.jsonl").write_text(text, encoding="utf-8")
        s = summarize(text.splitlines(), skill=self.name)
        with self.lock:
            self.spent += s["cost_usd"] or 0
        return {"fired": s["first_skill_call"] is not None, "first_skill_call": s["first_skill_call"],
                "subtype": s["subtype"], "cost_usd": s["cost_usd"], "tool_calls": len(s["tool_calls"]),
                "other_skills": [k for k in s["skills_called"] if not skill_matches(k, self.name)],
                "exit_code": proc.returncode}

    def run(self, jobs, queries):
        """jobs: [(query index, number of runs)] -> {query index: [run results]}"""
        out, numbered = {qi: [] for qi, _ in jobs}, []
        for qi, n in jobs:  # number runs across calls, so a top-up's traces do not overwrite the first ones
            first = self.started.get(qi, 0)
            self.started[qi] = first + n
            numbered += [(qi, first + r + 1) for r in range(n)]
        with cf.ThreadPoolExecutor(max_workers=self.args.parallel) as pool:
            futures = {pool.submit(self.one, qi, queries[qi], run_no): qi for qi, run_no in numbered}
            for f in cf.as_completed(futures):
                out[futures[f]].append(f.result())
        return out


class PluginEval:
    def __init__(self, args, skill_dir, name, out_dir):
        self.args, self.skill_dir, self.out_dir = args, skill_dir, out_dir
        self.match = rf'"skill"\s*:\s*"(?:[\w-]+:)?{re.escape(name)}"'
        self.batch = 0

    def run(self, jobs, queries):
        """Plugin eval takes one --runs for all its cases, so each distinct run count is a batch.
        Returns None when plugin eval wrote no result (the caller falls back to claude-p)."""
        out = {}
        for n in sorted({n for _, n in jobs}):
            self.batch += 1
            cases = self.out_dir / f"plugin-cases-{self.batch}"
            for qi in [qi for qi, k in jobs if k == n]:
                q = queries[qi]
                case = cases / f"{qi:02d}-{'pos' if q['should_trigger'] else 'neg'}"
                (case / "graders").mkdir(parents=True)
                plugin = os.path.relpath(self.skill_dir, case).replace(os.sep, "/")
                (case / "prompt.md").write_text(
                    f"---\nplugins: [\"{plugin}\"]\nmax_turns: 3\nallowed_tools: [{self.args.tools.replace(',', ', ')}]\n"
                    f"tags: [{q['split']}, {'positive' if q['should_trigger'] else 'negative'}]\n---\n\n{q['query']}\n",
                    encoding="utf-8")
                bounds = "min: 1" if q["should_trigger"] else "min: 0\nmax: 0"
                (case / "graders" / "skill.md").write_text(
                    f"---\ntype: tool_used\ntool: Skill\ninput_match: '{self.match}'\n{bounds}\n---\n", encoding="utf-8")
            result = self.out_dir / f"plugin-eval-{self.batch}.json"
            cmd = [shutil.which("claude") or "claude", "plugin", "eval", ".", "--eval-dir",
                   cases.relative_to(ROOT).as_posix(), "--ablation", "none", "--runs", str(n), "--model",
                   self.args.model, "--no-publish", "--trust-plugin", "--max-cost-usd", str(self.args.max_cost_usd),
                   "--json", str(result), "-j", str(self.args.parallel)]
            subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL)
            if not result.exists():
                return None
            data = json.loads(result.read_text(encoding="utf-8"))
            self.claude_version = data.get("claudeVersion")
            by_text = {queries[qi]["query"]: qi for qi, k in jobs if k == n}
            for case in data["cases"]:
                qi = by_text[case["promptMarkdown"].strip()]
                positive = queries[qi]["should_trigger"]
                out[qi] = [{"fired": r["graders"][0]["passed"] == positive, "first_skill_call": None,
                            "subtype": None, "cost_usd": r.get("costUsd"), "turns": r.get("turns")}
                           for r in case["arms"]["with"] if r.get("graders")]
        return out


def last_results(skill, exclude=None):
    """The latest stored result (correct or not) per query text, from earlier trigger summaries of this skill."""
    found = {}
    for p in [RUNS / "trigger-summary.json", *sorted(RUNS.glob("triggers/*/summary.json"))]:
        if not p.exists() or (exclude and p.parent == exclude):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("skill") in (None, skill):
            found.update({q["query"]: q["correct"] for q in d.get("queries", [])})
    return found


def score(q, runs):
    done = [r for r in runs if "skipped" not in r]
    fired = sum(r["fired"] for r in done)
    rate = fired / len(done) if done else None
    correct = None if rate is None else (rate >= 0.5 if q["should_trigger"] else rate < 0.5)
    unwanted = [r for r in done if r["fired"] != q["should_trigger"]]
    return {"runs": len(done), "fired": fired, "trigger_rate": None if rate is None else round(rate, 3),
            "correct": correct,
            # A positive's miss by result subtype: error_max_budget_usd = the budget stopped it; success = the agent
            # chose to do the task itself. A negative's unwanted firing is counted under "fired".
            "unwanted_by_subtype": {k: sum(1 for r in unwanted if (r.get("subtype") or "n/a") == k)
                                    for k in sorted({r.get("subtype") or "n/a" for r in unwanted})},
            "first_skill_calls": sorted(r["first_skill_call"] for r in done if r.get("first_skill_call")),
            "cost_usd": round(sum(r.get("cost_usd") or 0 for r in done), 4)}


def needs_top_up(q, row, previous, targets, confirm):
    """A query that missed, changed result since the last summary, or is a target of the edit."""
    if confirm <= 0 or row["runs"] >= confirm:
        return False
    targeted = any(t.lower() in q["query"].lower() for t in targets or [])
    changed = q["query"] in previous and row["correct"] is not None and previous[q["query"]] != row["correct"]
    missed = row["runs"] and row["fired"] != (row["runs"] if q["should_trigger"] else 0)
    return bool(targeted or changed or missed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skill-dir", type=Path, default=SKILL_DIR)
    ap.add_argument("--queries", type=Path, default=ROOT / "evals" / "trigger_queries.json")
    ap.add_argument("--runs", type=int, default=3, help="runs per query (Quick depth: 1, then the top-ups)")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--split", choices=["dev", "holdout"])
    ap.add_argument("--only", nargs="+", metavar="SUBSTR", help="run only queries containing one of these")
    ap.add_argument("--target", nargs="+", default=[], metavar="SUBSTR", help="queries the edit targets: topped up")
    ap.add_argument("--confirm-runs", type=int, default=5, help="top missed, changed and targeted queries up to this")
    ap.add_argument("--runner", choices=["auto", "plugin-eval", "claude-p"], default="auto")
    ap.add_argument("--neighbors", nargs="+", metavar="DIR",
                    help="other skills to install alongside (default: ~/.claude/skills/*), or 'none'")
    ap.add_argument("--tools", default="Skill,Read,Glob,Grep",
                    help="built-in tools the agent gets, comma-separated; 'default' for all (claude-p only)")
    ap.add_argument("--budget", type=float, default=0.5, help="max USD per claude-p run")
    ap.add_argument("--max-cost-usd", type=float, default=10.0, help="stop starting runs past this total")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per claude-p run")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--keep-traces", action="store_true", help="keep each claude-p run's stream-json trace")
    args = ap.parse_args(argv)
    if args.skill_dir is None:
        sys.exit("pass --skill-dir: the repository root has no single skill folder")
    name = skill_name(args.skill_dir)
    queries = select(json.loads(args.queries.read_text(encoding="utf-8")), args.split, args.only)
    if not queries:
        sys.exit("no queries selected")
    candidates = [] if args.neighbors == ["none"] else \
        [Path(p) for p in args.neighbors] if args.neighbors else default_neighbors(args.skill_dir)
    neighbors = usable_neighbors(candidates, args.skill_dir)
    claude = shutil.which("claude") or "claude"
    runner = choose_runner(args.runner, queries, neighbors, lambda: plugin_eval_supported(claude))
    if runner == "plugin-eval" and args.tools == "default":
        sys.exit("--tools default needs --runner claude-p")
    if runner == "plugin-eval" and (neighbors or any(q.get("fixture") for q in queries)):
        sys.exit("plugin eval loads only the skill under test and no fixtures here: use --runner claude-p, "
                 "or --neighbors none and queries without fixtures")
    out_dir = new_run_dir(RUNS / "triggers", dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    claude_p = ClaudeP(args, args.skill_dir, name, neighbors, out_dir)
    engine = PluginEval(args, args.skill_dir, name, out_dir) if runner == "plugin-eval" else claude_p
    print(f"{len(queries)} queries x {args.runs} runs, runner {runner}, model {args.model}, "
          f"neighbours: {[skill_name(n) for n in neighbors] or 'none (the skill alone)'}", flush=True)

    def execute(jobs):
        nonlocal runner, engine
        got = engine.run(jobs, queries)
        if got is None:  # plugin eval wrote nothing: fall back
            print("plugin eval wrote no result; falling back to claude -p", flush=True)
            runner, engine = "claude-p", claude_p
            got = engine.run(jobs, queries)
        return got

    results = execute([(qi, args.runs) for qi in range(len(queries))])
    previous = last_results(name, exclude=out_dir)
    rows = {qi: score(queries[qi], results[qi]) for qi in results}
    top_up = [(qi, args.confirm_runs - rows[qi]["runs"]) for qi in rows
              if needs_top_up(queries[qi], rows[qi], previous, args.target, args.confirm_runs)]
    if top_up:
        print(f"topping up {len(top_up)} queries (missed, changed or targeted) to {args.confirm_runs} runs", flush=True)
        for qi, more in execute(top_up).items():
            results[qi] += more
            rows[qi] = dict(score(queries[qi], results[qi]), topped_up=True)

    table, budget_stops, chose_itself = [], 0, 0
    for qi, q in enumerate(queries):
        row = dict(rows[qi], query=q["query"], split=q["split"], should_trigger=q["should_trigger"],
                   fixture=q.get("fixture"), fixture_sha256=tree_hash(ROOT / q["fixture"]) if q.get("fixture") else None,
                   changed_since_last=None if q["query"] not in previous or rows[qi]["correct"] is None
                   else previous[q["query"]] != rows[qi]["correct"], per_run=results[qi])
        table.append(row)
        if q["should_trigger"]:
            budget_stops += row["unwanted_by_subtype"].get("error_max_budget_usd", 0)
            chose_itself += row["unwanted_by_subtype"].get("success", 0)
        mark = {True: "OK ", False: "BAD", None: "?  "}[row["correct"]]
        print(f"{mark} {row['fired']}/{row['runs']} {'+' if q['should_trigger'] else '-'} {q['query'][:70]}"
              + (f"  misses: {row['unwanted_by_subtype']}" if q["should_trigger"] and row["unwanted_by_subtype"] else "")
              + ("  [changed]" if row["changed_since_last"] else ""), flush=True)
    scored = [r for r in table if r["correct"] is not None]
    summary = {"skill": name, "skill_sha256": content_hash(args.skill_dir), "runner": runner, "model": args.model,
               "claude_version": getattr(engine, "claude_version", None) or subprocess.run(
                   [claude, "--version"], capture_output=True, text=True).stdout.strip(),
               "runs_per_query": args.runs, "confirm_runs": args.confirm_runs, "budget_usd": args.budget,
               "tools": args.tools,
               "neighbors": [{"name": skill_name(n), "sha256": content_hash(n)[:12]} for n in neighbors],
               "accuracy": round(sum(r["correct"] for r in scored) / len(scored), 3) if scored else None,
               "n_queries": len(table), "cost_usd": round(sum(r["cost_usd"] for r in table), 4), "queries": table}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"trigger accuracy {summary['accuracy']} over {len(scored)} queries; cost ${summary['cost_usd']}; "
          f"{out_dir.relative_to(ROOT).as_posix()}/summary.json")
    if runner == "claude-p":
        print(f"positive misses by result subtype: success with no Skill call (the agent did the task itself) "
              f"{chose_itself}; error_max_budget_usd (the budget stopped it: re-run with a larger --budget "
              f"before counting it) {budget_stops}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

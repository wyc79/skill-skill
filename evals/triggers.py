"""Trigger evaluation for skill-skill with `claude plugin eval` (no custom runner needed).

Generates one plugin-eval case per query in trigger_queries.json under evals/runs/trigger-cases/
(gitignored), each pointing at ../../../../skill-skill and graded by a `tool_used: Skill`
grader (positives: fired at least once; negatives: never fired). Cases grant no shell
tools, so this runs on native Windows too. Then it reports per-query trigger rates.

Usage: python evals/triggers.py [--runs 3] [--model sonnet] [--split dev|holdout]
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "evals" / "runs" / "trigger-cases"
MATCH = r'"skill"\s*:\s*"(?:[\w-]+:)?skill-skill"'


def write_cases(queries):
    if CASES.exists():
        shutil.rmtree(CASES)
    for i, q in enumerate(queries):
        slug = re.sub(r"[^a-z0-9]+", "-", q["query"].lower())[:40].strip("-")
        case = CASES / f"{i:02d}-{'pos' if q['should_trigger'] else 'neg'}-{slug}"
        (case / "graders").mkdir(parents=True)
        (case / "prompt.md").write_text(
            "---\nplugins: [\"../../../../skill-skill\"]\nmax_turns: 3\n"
            "allowed_tools: [Skill, Read, Glob, Grep]\n"
            f"tags: [{q['split']}, {'positive' if q['should_trigger'] else 'negative'}]\n---\n\n{q['query']}\n",
            encoding="utf-8")
        bounds = "min: 1" if q["should_trigger"] else "min: 0\nmax: 0"
        (case / "graders" / "skill.md").write_text(
            f"---\ntype: tool_used\ntool: Skill\ninput_match: '{MATCH}'\n{bounds}\n---\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--split", choices=["dev", "holdout"])
    ap.add_argument("--max-cost-usd", default="10")
    args = ap.parse_args()
    queries = json.loads((ROOT / "evals" / "trigger_queries.json").read_text(encoding="utf-8"))
    if args.split:
        queries = [q for q in queries if q["split"] == args.split]
    write_cases(queries)
    out = ROOT / "evals" / "runs" / "trigger-results.json"
    cmd = [shutil.which("claude") or "claude", "plugin", "eval", ".", "--eval-dir", "evals/runs/trigger-cases",
           "--ablation", "none", "--runs", str(args.runs), "--model", args.model, "--no-publish",
           "--trust-plugin", "--max-cost-usd", args.max_cost_usd, "--json", str(out), "-j", "4"]
    proc = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL)
    data = json.loads(out.read_text(encoding="utf-8"))
    by_text = {q["query"]: q for q in queries}
    rows, correct = [], 0
    for case in data["cases"]:
        q = by_text[case["promptMarkdown"].strip()]
        runs = case["arms"]["with"]
        # The grader passes when the run behaved as wanted: fired (positives) or stayed silent (negatives).
        fired = [r["graders"][0]["passed"] == q["should_trigger"] for r in runs if r["graders"]]
        rate = sum(fired) / len(fired) if fired else 0.0
        ok = rate >= 0.5 if q["should_trigger"] else rate < 0.5
        correct += ok
        rows.append({"query": q["query"], "split": q["split"], "should_trigger": q["should_trigger"],
                     "trigger_rate": round(rate, 3), "correct": ok, "runs": len(runs)})
        print(f"{'OK ' if ok else 'BAD'} rate={rate:.2f} {'+' if q['should_trigger'] else '-'} {q['query'][:70]}")
    summary = {"accuracy": round(correct / len(rows), 3), "n_queries": len(rows), "runs_per_query": args.runs,
               "model": args.model, "cost_usd": data.get("costUsd"), "claude_version": data.get("claudeVersion"),
               "queries": rows}
    (ROOT / "evals" / "runs" / "trigger-summary.json").write_text(json.dumps(summary, indent=2))
    print(f"trigger accuracy {summary['accuracy']} over {len(rows)} queries; cost ${data.get('costUsd')}")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())

"""Cross-round results table from evals/results/records.jsonl (written by eval_record.py).

One row per record, oldest first: date, skill version, condition, commit, content hash, model,
runs, and the chosen metrics. A metric that was not measured shows "n/a", never 0.

Usage: python evals/records_table.py [--records evals/results/records.jsonl] [--skill NAME]
           [--condition SUBSTR] [--metrics pass_rate,pass_rate_baseline,...] [--format md|tsv]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_METRICS = ["pass_rate", "pass_rate_baseline", "pass_rate_previous", "delta_pass_rate", "trigger_accuracy",
                   "requirement_coverage", "cost_usd"]


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def fmt(value, metric=""):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}" if "cost" in metric else f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def row(rec, metrics):
    skill, params = rec.get("skill", {}), rec.get("params", {})
    git = skill.get("git") or {}
    commit = (git.get("commit") or "")[:7] + ("+dirty" if git.get("dirty") else "") if git else "n/a"
    runs = params.get("runs_per_case") or params.get("runs_per_query")
    cells = [rec.get("timestamp", "")[:10], skill.get("version") or "n/a", rec.get("condition", ""), commit,
             (skill.get("content_sha256") or "")[:12] or "n/a", params.get("model", "n/a"), runs or "n/a"]
    # Absent and listed-as-unavailable both mean "not measured": shown as n/a, never as 0.
    return cells + [fmt(rec.get("metrics", {}).get(m), m) for m in metrics]


def table(records, metrics, skill=None, condition=None, sep=None):
    head = ["Date", "Version", "Condition", "Commit", "Skill hash", "Model", "Runs", *metrics]
    rows = [row(r, metrics) for r in records
            if (not skill or r.get("skill", {}).get("name") == skill)
            and (not condition or condition.lower() in r.get("condition", "").lower())]
    if sep:
        return "\n".join(sep.join(map(str, cells)) for cells in [head, *rows])
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(map(str, cells)) + " |" for cells in rows])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--records", type=Path, default=ROOT / "evals" / "results" / "records.jsonl")
    ap.add_argument("--skill", help="only records of this skill name")
    ap.add_argument("--condition", help="only records whose condition contains this text")
    ap.add_argument("--metrics", default=",".join(DEFAULT_METRICS), help="comma-separated metric names")
    ap.add_argument("--format", choices=["md", "tsv"], default="md")
    args = ap.parse_args(argv)
    metrics = [m.strip() for m in args.metrics.split(",") if m.strip()]
    print(table(load(args.records), metrics, args.skill, args.condition, "\t" if args.format == "tsv" else None))


if __name__ == "__main__":
    sys.exit(main())

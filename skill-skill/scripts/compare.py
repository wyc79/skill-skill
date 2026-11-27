"""Compare two evaluation conditions case by case, using statistics that fit the data.

Input: JSONL (or a JSON list) of rows with "case", "condition" and a metric column, one
row per run, for example {"case": "dates", "condition": "current", "passed": true}.
Boolean metrics get exact McNemar (one run per case) or Wilcoxon on per-case pass rates
(several runs); numeric metrics get Wilcoxon (or a paired t-test with --test t) and a
bootstrap CI of the mean paired difference. Below --min-n paired cases only descriptive
statistics are printed. Without SciPy, only descriptive statistics are printed.

  python scripts/compare.py rows.jsonl --a baseline --b current --metric passed
"""
import argparse
import json
import statistics as st
import sys
from collections import defaultdict


def load(path):
    text = open(path, encoding="utf-8").read().strip()
    return json.loads(text) if text.startswith("[") else [json.loads(l) for l in text.splitlines() if l.strip()]


def describe(values):
    vals = [float(v) for v in values]
    d = {"n": len(vals), "mean": st.fmean(vals), "median": st.median(vals), "min": min(vals), "max": max(vals)}
    d["sd"] = st.stdev(vals) if len(vals) > 1 else None
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def main():
    ap = argparse.ArgumentParser(description="Paired comparison of two evaluation conditions.")
    ap.add_argument("rows")
    ap.add_argument("--a", required=True, help="reference condition, e.g. baseline")
    ap.add_argument("--b", required=True, help="condition under test, e.g. current")
    ap.add_argument("--metric", required=True)
    ap.add_argument("--min-n", type=int, default=8, help="paired cases required before any hypothesis test")
    ap.add_argument("--test", choices=["wilcoxon", "t"], default="wilcoxon", help="for numeric metrics")
    ap.add_argument("--higher-is-better", action=argparse.BooleanOptionalAction, default=True)
    args = ap.parse_args()

    runs = defaultdict(lambda: defaultdict(list))
    for r in load(args.rows):
        if r.get("condition") in (args.a, args.b) and r.get(args.metric) is not None:
            runs[r["condition"]][r["case"]].append(r[args.metric])
    binary = all(isinstance(v, bool) for c in runs.values() for vs in c.values() for v in vs)
    paired = sorted(set(runs[args.a]) & set(runs[args.b]))
    report = {"metric": args.metric, "binary": binary, "paired_cases": len(paired),
              "unpaired_cases": sorted(set(runs[args.a]) ^ set(runs[args.b]))}

    for cond in (args.a, args.b):
        allv = [float(v) for vs in runs[cond].values() for v in vs]
        if not allv:
            sys.exit(f"no rows for condition {cond!r} with metric {args.metric!r}")
        report[cond] = describe(allv)
        per_case = {c: st.fmean(map(float, vs)) for c, vs in runs[cond].items()}
        worst = min(per_case, key=per_case.get) if args.higher_is_better else max(per_case, key=per_case.get)
        report[cond]["worst_case"] = {worst: round(per_case[worst], 4)}
        if binary:
            report[cond]["failure_rate"] = round(1 - st.fmean(allv), 4)

    a = [st.fmean(map(float, runs[args.a][c])) for c in paired]
    b = [st.fmean(map(float, runs[args.b][c])) for c in paired]
    diffs = [y - x for x, y in zip(a, b)]
    if diffs:
        report["mean_difference"] = round(st.fmean(diffs), 4)
        if not binary and len(diffs) > 1 and st.stdev(diffs) > 0:
            report["cohens_dz"] = round(st.fmean(diffs) / st.stdev(diffs), 3)
    one_run = binary and all(len(runs[k][c]) == 1 for k in (args.a, args.b) for c in paired)
    if one_run:
        report["discordant"] = {"a_only_pass": sum(1 for x, y in zip(a, b) if x and not y),
                                "b_only_pass": sum(1 for x, y in zip(a, b) if y and not x)}

    if len(paired) < args.min_n:
        report["test"] = f"none: {len(paired)} paired cases < --min-n {args.min_n}; descriptive statistics only"
    else:
        try:
            from scipy import stats
            import numpy as np
        except ImportError:
            report["test"] = "none: SciPy not installed; descriptive statistics only"
        else:
            if one_run:
                k, n = report["discordant"]["b_only_pass"], sum(report["discordant"].values())
                report["test"] = "exact McNemar (binomial on discordant pairs)"
                report["p_value"] = None if n == 0 else round(stats.binomtest(k, n, 0.5).pvalue, 4)
            elif all(d == 0 for d in diffs):
                report["test"] = "none: all paired differences are zero"
            else:
                if args.test == "t" and not binary:
                    report["test"], res = "paired t-test", stats.ttest_rel(b, a)
                else:
                    report["test"], res = "Wilcoxon signed-rank", stats.wilcoxon(b, a)
                report["p_value"] = round(float(res.pvalue), 4)
                ci = stats.bootstrap((np.array(diffs),), np.mean, confidence_level=0.95,
                                     method="percentile", random_state=0).confidence_interval
                report["mean_difference_ci95"] = [round(float(ci.low), 4), round(float(ci.high), 4)]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

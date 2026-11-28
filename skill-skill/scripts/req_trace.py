"""Trace requirements to eval cases and tests, and report requirement coverage.

A requirement is defined where its ID starts a Markdown table row, list item, heading or
bold lead-in ("| R3 | ...", "- R3 ...", "**REQ-3 Grouping.**"), or as {"id": ...} in a JSON
list. IDs defined under a heading that mentions "out of scope" or "non-goal" are reported
separately, not counted as untested. Eval cases link through a "requirements" list in
evals.json; test files link by mentioning the ID (test name, docstring or comment).
Optional per-case results ({"case-id": true|false}) add a verified coverage figure.

  python scripts/req_trace.py --requirements evals/requirements.md --evals evals/evals.json \
      --tests "tests/*.py" --out evals/results/req-trace.json
"""
import argparse
import json
import re
from pathlib import Path

LEAD = r"^\s*(?:\|\s*|[-*+]\s+|#{1,6}\s+|\d+\.\s+)?(?:\*\*)?"


def defined_ids(path, pattern):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        items = json.loads(text)
        items = items.get("requirements", items) if isinstance(items, dict) else items
        return {str(i["id"]): {"text": i.get("text", ""), "in_scope": i.get("in_scope", True)} for i in items}, []
    found, out_of_scope, heading = {}, [], ""
    for line in text.splitlines():
        if re.match(r"^\s*#{1,6}\s", line):
            heading = line
        m = re.match(LEAD + rf"({pattern})\b", line)
        if m and m.group(1) not in found:
            scoped = not re.search(r"out of scope|non-?goals?", heading + " " + line, re.I)
            found[m.group(1)] = {"text": line.strip()[:160], "in_scope": scoped}
            if not scoped:
                out_of_scope.append(m.group(1))
    return found, out_of_scope


def load_cases(paths):
    cases = []
    for p in paths:
        data = json.loads(Path(p).read_text(encoding="utf-8"))
        cases += data.get("evals", []) if isinstance(data, dict) else data
    return cases


def main():
    ap = argparse.ArgumentParser(description="Requirement-to-test traceability and coverage.")
    ap.add_argument("--requirements", required=True, type=Path)
    ap.add_argument("--evals", nargs="+", required=True, help="evals.json file(s)")
    ap.add_argument("--tests", nargs="*", default=[], help="glob(s) of test files that mention requirement IDs")
    ap.add_argument("--case-results", type=Path, help='JSON {"case-id": true|false} from the latest run')
    ap.add_argument("--id-pattern", default=r"REQ-\d+|R\d+")
    ap.add_argument("--out", type=Path, help="also write the JSON report here")
    args = ap.parse_args()

    reqs, out_of_scope = defined_ids(args.requirements, args.id_pattern)
    in_scope = [r for r, v in reqs.items() if v["in_scope"]]
    per = {r: {"evals": [], "tests": []} for r in reqs}
    unknown, unlinked = set(), []
    for case in load_cases(args.evals):
        ids = case.get("requirements") or []
        if not ids:
            unlinked.append(case.get("id"))
        for r in ids:
            (per[r]["evals"].append(case.get("id")) if r in per else unknown.add(r))
    for pattern in args.tests:
        for f in sorted(Path().glob(pattern)):
            text = f.read_text(encoding="utf-8", errors="replace")
            for r in reqs:
                if re.search(rf"(?<![\w-]){re.escape(r)}(?![\w])", text):
                    per[r]["tests"].append(f.as_posix())

    covered = [r for r in in_scope if per[r]["evals"] or per[r]["tests"]]
    report = {
        "format": "requirement-trace/1",
        "requirements_total": len(in_scope),
        "requirement_coverage": round(len(covered) / len(in_scope), 4) if in_scope else None,
        "uncovered": [r for r in in_scope if r not in covered],
        "covered_by_evals": [r for r in in_scope if per[r]["evals"]],
        "covered_by_tests_only": [r for r in in_scope if per[r]["tests"] and not per[r]["evals"]],
        "out_of_scope": out_of_scope,
        "unknown_ids": sorted(unknown),
        "cases_without_requirements": unlinked,
        "per_requirement": per,
    }
    if args.case_results:
        results = json.loads(args.case_results.read_text(encoding="utf-8"))
        failing = [r for r in in_scope if any(results.get(c) is False for c in per[r]["evals"])]
        verified = [r for r in in_scope if per[r]["evals"] and all(results.get(c) is True for c in per[r]["evals"])]
        report["requirement_coverage_verified"] = round(len(verified) / len(in_scope), 4) if in_scope else None
        report["failing"] = failing
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()

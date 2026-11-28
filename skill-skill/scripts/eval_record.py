"""Record one skill evaluation result with identity, environment and metrics.

Appends a JSON line to a local file (default evals/results/records.jsonl) and, only
with --mlflow, logs the same record to MLflow. Metrics are extracted from recognized
result files, one or more --results: Waza results JSON, `claude plugin eval`
aggregate-result.json, Agent Skills benchmark.json, coverage.py JSON, Cobertura XML
(coverage.xml), and req_trace.py reports. Add others with --metric (e.g. mutation_score).
A metric that was not measured is listed under "unavailable" -- it is never written as 0.

Example:
  python scripts/eval_record.py --skill ./my-skill --condition current \
      --results evals/runs/waza.json --results coverage.xml --param model=claude-sonnet-5-5 \
      --param eval_set=evals/evals.json@v3 --metric human_interventions=0
"""
import argparse
import datetime as dt
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

STANDARD = ["pass_rate", "pass_rate_baseline", "delta_pass_rate", "trigger_accuracy",
            "requirement_coverage", "code_coverage", "mutation_score",
            "tokens", "duration_s", "cost_usd", "human_interventions", "retries"]
TOOLS = {"claude": ["claude", "--version"], "waza": ["waza", "--version"], "codex": ["codex", "--version"],
         "promptfoo": ["promptfoo", "--version"], "git": ["git", "--version"]}


def sh(cmd, cwd=None):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def frontmatter(skill_md):
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"---\s*\n(.*?)\n---", text, re.S)
    block = m.group(1) if m else ""
    name = re.search(r"^name:\s*(.+)$", block, re.M)
    version = re.search(r"^\s+version:\s*[\"']?([^\"'\n]+)", block, re.M)  # metadata.version
    return (name.group(1).strip() if name else None), (version.group(1).strip() if version else None)


def content_hash(skill_dir):
    """SHA-256 of the skill folder. CRLF is read as LF, so the same skill checked out with
    different line endings (git autocrlf, git archive on Windows) has the same identity."""
    h = hashlib.sha256()
    for p in sorted(skill_dir.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(skill_dir).as_posix().encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def git_identity(skill_dir):
    commit = sh(["git", "rev-parse", "HEAD"], cwd=skill_dir)
    if commit is None:
        return None
    status = sh(["git", "status", "--porcelain", "--", "."], cwd=skill_dir)
    return {"commit": commit, "dirty": bool(status), "describe": sh(["git", "describe", "--tags", "--always", "--dirty"], cwd=skill_dir),
            "branch": sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=skill_dir)}


def extract(data):
    """Return (format, metrics) for result files whose schema has been checked against real output."""
    if isinstance(data, dict) and "summary" in data and "success_rate" in data.get("summary", {}):
        s = data["summary"]
        m = {"pass_rate": s.get("success_rate"), "aggregate_score": s.get("aggregate_score"),
             "duration_s": s["duration_ms"] / 1000 if s.get("duration_ms") is not None else None}
        if data.get("trigger_metrics"):
            m["trigger_accuracy"] = data["trigger_metrics"].get("accuracy")
        impacts = [t["skill_impact"]["delta"] for t in data.get("tasks", []) if t.get("skill_impact")]
        if impacts:
            m["delta_pass_rate"] = sum(impacts) / len(impacts)
        return "waza", m
    if isinstance(data, dict) and "suite" in data and "cases" in data and "aggregates" in data:
        cases = data["cases"]
        without = [c["aggregates"]["passRateWithout"] for c in cases if "passRateWithout" in c.get("aggregates", {})]
        return "claude-plugin-eval", {
            "pass_rate": data["aggregates"].get("overallPassRate"), "score": data["aggregates"].get("overallScore"),
            "pass_rate_baseline": sum(without) / len(without) if without else None,
            "delta_pass_rate": data["aggregates"].get("meanDelta") if without else None,
            "cost_usd": data.get("costUsd"), "duration_s": data.get("durationSeconds")}
    if isinstance(data, dict) and "run_summary" in data:
        rs = data["run_summary"]
        get = lambda cfg, k: (rs.get(cfg, {}).get(k) or {}).get("mean")
        with_, without = get("with_skill", "pass_rate"), get("without_skill", "pass_rate")
        # skill-creator writes delta as a display string ("+0.24"); derive it from the two measured means.
        delta = with_ - without if with_ is not None and without is not None else None
        return "agentskills-benchmark", {
            "pass_rate": with_, "pass_rate_baseline": without, "delta_pass_rate": delta,
            "tokens": get("with_skill", "tokens"), "duration_s": get("with_skill", "time_seconds")}
    if isinstance(data, dict) and "percent_covered" in data.get("totals", {}):  # coverage.py `coverage json`
        t = data["totals"]
        # With branch measurement, percent_covered combines lines and branches; keep them apart.
        lines = t.get("percent_statements_covered", t["percent_covered"] if not t.get("num_branches") else None)
        return "coverage.py", {
            "code_coverage": lines / 100 if lines is not None else None,
            "branch_coverage": t["covered_branches"] / t["num_branches"] if t.get("num_branches") else None,
            "combined_coverage": t["percent_covered"] / 100 if t.get("num_branches") else None}
    if isinstance(data, dict) and str(data.get("format", "")).startswith("requirement-trace"):
        return "requirement-trace", {"requirement_coverage": data.get("requirement_coverage"),
                                     "requirement_coverage_verified": data.get("requirement_coverage_verified")}
    return "unknown", {}


def extract_file(path):
    raw = path.read_bytes()
    if path.suffix.lower() == ".xml":  # Cobertura: <coverage line-rate=".." branch-rate=".." branches-valid="..">
        root = ET.fromstring(raw)
        if root.tag != "coverage" or "line-rate" not in root.attrib:
            return raw, "unknown", {}
        branches = int(root.get("branches-valid", "0") or 0)
        return raw, "cobertura", {"code_coverage": float(root.get("line-rate")),
                                  "branch_coverage": float(root.get("branch-rate")) if branches else None}
    fmt, metrics = extract(json.loads(raw.decode("utf-8")))
    return raw, fmt, metrics


def portable_uri(uri):
    """Write a local store under the working directory as a relative URI, so committed records
    do not leak absolute paths (user names). Remote URIs are kept as they are."""
    for prefix in ("sqlite:///", "file:///", "file:"):
        if uri.startswith(prefix):
            try:
                return prefix.rstrip("/") + ("///" if prefix != "file:" else "") + \
                    Path(uri[len(prefix):]).resolve().relative_to(Path.cwd().resolve()).as_posix()
            except ValueError:
                return prefix + "<local path outside the working directory>"
    return uri


def kv(items):
    out = {}
    for item in items or []:
        k, _, v = item.partition("=")
        out[k.strip()] = v.strip()
    return out


def main():
    ap = argparse.ArgumentParser(description="Record a skill evaluation result (JSONL, optional MLflow).")
    ap.add_argument("--skill", required=True, type=Path, help="skill directory (contains SKILL.md)")
    ap.add_argument("--condition", required=True, help="e.g. baseline | previous | current")
    ap.add_argument("--results", type=Path, action="append", default=[],
                    help="result file: runner output, coverage.json/coverage.xml, req_trace report (repeatable)")
    ap.add_argument("--metric", action="append", help="name=number (repeatable)")
    ap.add_argument("--param", action="append", help="name=value: model, eval_set, runs, rubric, seed... (repeatable)")
    ap.add_argument("--tag", action="append", help="name=value (repeatable)")
    ap.add_argument("--out", type=Path, default=Path("evals/results/records.jsonl"))
    ap.add_argument("--mlflow", action="store_true", help="also log to MLflow (MLFLOW_TRACKING_URI or --tracking-uri)")
    ap.add_argument("--tracking-uri")
    ap.add_argument("--experiment")
    ap.add_argument("--log-artifact", action="store_true",
                    help="upload the results file to MLflow (may contain raw outputs; only with the user's consent)")
    args = ap.parse_args()

    skill_md = args.skill / "SKILL.md"
    if not skill_md.exists():
        sys.exit(f"no SKILL.md in {args.skill}")
    name, version = frontmatter(skill_md)

    metrics, results_meta = {}, []
    for path in args.results:
        raw, fmt, found = extract_file(path)
        metrics.update({k: v for k, v in found.items() if v is not None})
        results_meta.append({"path": path.as_posix(), "sha256": hashlib.sha256(raw).hexdigest(), "format": fmt})
    fmt = ",".join(r["format"] for r in results_meta) or "none"
    for k, v in kv(args.metric).items():
        metrics[k] = float(v)
    metrics = {k: v for k, v in metrics.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}

    tools = {t: sh(cmd) for t, cmd in TOOLS.items()}
    try:
        import mlflow  # noqa: F401
        tools["mlflow"] = mlflow.__version__
    except ImportError:
        tools["mlflow"] = None
    record = {
        "schema": "skill-eval-record/2",
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "skill": {"name": name, "version": version, "path": args.skill.as_posix(),
                  "content_sha256": content_hash(args.skill), "git": git_identity(args.skill)},
        "condition": args.condition,
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "tools": {k: v for k, v in tools.items() if v}, "tools_unavailable": [k for k, v in tools.items() if not v]},
        "params": kv(args.param),
        "results_files": results_meta,
        "metrics": metrics,
        "unavailable": [m for m in STANDARD if m not in metrics],
        "tags": kv(args.tag),
    }

    if args.mlflow:
        import mlflow
        if args.tracking_uri:
            mlflow.set_tracking_uri(args.tracking_uri)
        mlflow.set_experiment(args.experiment or f"skill-{name}")
        git = record["skill"]["git"] or {}
        with mlflow.start_run(run_name=f"{name}-{args.condition}") as run:
            mlflow.log_params({"condition": args.condition, "skill_version": version or "unversioned",
                               "results_format": fmt, **record["params"]})
            mlflow.set_tags({"skill": name, "git_commit": git.get("commit", "unavailable"),
                             "git_dirty": str(git.get("dirty", "unavailable")), "content_sha256": record["skill"]["content_sha256"],
                             "unavailable_metrics": ",".join(record["unavailable"]), **record["tags"]})
            if metrics:
                mlflow.log_metrics(metrics)
            mlflow.log_dict(record, "record.json")
            if args.log_artifact:
                for path in args.results:
                    mlflow.log_artifact(str(path))
            record["mlflow"] = {"tracking_uri": portable_uri(mlflow.get_tracking_uri()), "run_id": run.info.run_id}

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    print(json.dumps({"written": args.out.as_posix(), "format": fmt, "metrics": metrics,
                      "unavailable": record["unavailable"], "mlflow": record.get("mlflow")}, indent=2))


if __name__ == "__main__":
    main()

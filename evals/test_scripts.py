"""Deterministic tests for skill-skill/scripts. Run: python -m pytest evals/test_scripts.py -q

Result-file fixtures mirror the structure of real outputs captured in November 2026
(Waza 0.42.0 results schema 1.9; `claude plugin eval` schemaVersion 1 from Claude Code
2.1.331), trimmed to the fields the parser reads, with local paths removed.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill-skill" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import eval_record  # noqa: E402

WAZA = {"schemaVersion": "1.9", "eval_name": "code-explainer-eval", "config": {"engine_type": "mock"},
        "summary": {"total_tests": 4, "succeeded": 3, "failed": 1, "success_rate": 0.75, "aggregate_score": 0.8,
                    "duration_ms": 4983},
        "tasks": [{"test_id": "t1", "stats": {"pass_rate": 1}, "skill_impact": {"delta": 0.5}},
                  {"test_id": "t2", "stats": {"pass_rate": 0.5}, "skill_impact": {"delta": 0.25}}],
        "trigger_metrics": {"accuracy": 0.9, "precision": 1, "recall": 0.8}}
PLUGIN_EVAL = {"schemaVersion": 1, "claudeVersion": "2.1.331", "durationSeconds": 10, "costUsd": 0.0043,
               "suite": {"ablation": "with-without", "plugins": [{"name": "zebra-skill"}]},
               "cases": [{"name": "c1", "aggregates": {"passRate": 1, "passRateWithout": 0, "delta": 1}},
                         {"name": "c2", "aggregates": {"passRate": 1, "passRateWithout": 0.5, "delta": 0.5}}],
               "aggregates": {"casesTotal": 2, "overallScore": 1, "overallPassRate": 1, "meanDelta": 0.75}}
BENCHMARK = {"run_summary": {"with_skill": {"pass_rate": {"mean": 0.9}, "tokens": {"mean": 1200}, "time_seconds": {"mean": 30}},
                             "without_skill": {"pass_rate": {"mean": 0.4}}, "delta": {"pass_rate": "+0.50"}}}


def test_extract_waza():
    fmt, m = eval_record.extract(WAZA)
    assert fmt == "waza"
    assert m["pass_rate"] == 0.75 and m["trigger_accuracy"] == 0.9
    assert m["duration_s"] == pytest.approx(4.983) and m["delta_pass_rate"] == pytest.approx(0.375)


def test_extract_plugin_eval():
    fmt, m = eval_record.extract(PLUGIN_EVAL)
    assert fmt == "claude-plugin-eval"
    assert m["pass_rate"] == 1 and m["pass_rate_baseline"] == 0.25 and m["delta_pass_rate"] == 0.75
    assert m["cost_usd"] == 0.0043


def test_extract_benchmark_derives_delta_from_means():
    fmt, m = eval_record.extract(BENCHMARK)
    assert fmt == "agentskills-benchmark"
    assert m["pass_rate"] == 0.9 and m["pass_rate_baseline"] == 0.4
    assert m["delta_pass_rate"] == pytest.approx(0.5)  # not parsed from the "+0.50" display string


def test_extract_benchmark_without_baseline_has_no_delta():
    fmt, m = eval_record.extract({"run_summary": {"with_skill": {"pass_rate": {"mean": 0.9}}}})
    assert m["pass_rate_baseline"] is None and m["delta_pass_rate"] is None


def test_unknown_format():
    assert eval_record.extract({"foo": 1}) == ("unknown", {})


def test_portable_uri_hides_absolute_local_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    inside = (tmp_path / "mlflow.db").as_posix()
    assert eval_record.portable_uri(f"sqlite:///{inside}") == "sqlite:///mlflow.db"
    assert "outside" in eval_record.portable_uri("sqlite:///" + (tmp_path.parent / "x.db").as_posix())
    assert eval_record.portable_uri("http://mlflow.example:5000") == "http://mlflow.example:5000"


def make_skill(tmp_path):
    skill = tmp_path / "demo-skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: demo-skill\ndescription: Demo. Use when testing.\n"
                                    "metadata:\n  version: \"1.2.0\"\n---\nBody\n", encoding="utf-8")
    return skill


def run_record(tmp_path, *extra):
    out = tmp_path / "records.jsonl"
    cmd = [sys.executable, str(SCRIPTS / "eval_record.py"), "--skill", str(make_skill(tmp_path)),
           "--condition", "current", "--out", str(out), *extra]
    subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=tmp_path)
    return [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]


def test_record_marks_unmeasured_metrics_unavailable(tmp_path):
    res = tmp_path / "waza.json"
    res.write_text(json.dumps(WAZA), encoding="utf-8")
    (rec,) = run_record(tmp_path, "--results", str(res), "--metric", "human_interventions=0", "--param", "model=m1")
    assert rec["skill"]["name"] == "demo-skill" and rec["skill"]["version"] == "1.2.0"
    assert rec["metrics"]["human_interventions"] == 0  # explicitly measured zero stays zero
    assert "tokens" in rec["unavailable"] and "cost_usd" in rec["unavailable"]
    assert "tokens" not in rec["metrics"]
    assert rec["results_file"]["format"] == "waza" and len(rec["results_file"]["sha256"]) == 64
    assert rec["params"] == {"model": "m1"}


def test_record_logs_to_local_mlflow(tmp_path):
    pytest.importorskip("mlflow")
    uri = (tmp_path / "mlflow.db").as_uri().replace("file:", "sqlite:", 1)
    (rec,) = run_record(tmp_path, "--metric", "pass_rate=0.5", "--mlflow", "--tracking-uri", uri)
    assert rec["mlflow"]["run_id"]
    import mlflow
    mlflow.set_tracking_uri(uri)
    run = mlflow.get_run(rec["mlflow"]["run_id"])
    assert run.data.metrics["pass_rate"] == 0.5
    assert run.data.tags["skill"] == "demo-skill"


def compare(tmp_path, rows, *extra):
    p = tmp_path / "rows.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "compare.py"), str(p), *extra],
                       check=True, capture_output=True, text=True)
    return json.loads(r.stdout)


def test_compare_refuses_tests_on_small_samples(tmp_path):
    rows = [{"case": f"c{i}", "condition": c, "passed": c == "current"} for i in range(5) for c in ("baseline", "current")]
    rep = compare(tmp_path, rows, "--a", "baseline", "--b", "current", "--metric", "passed")
    assert rep["paired_cases"] == 5 and rep["test"].startswith("none")
    assert "p_value" not in rep
    assert rep["discordant"] == {"a_only_pass": 0, "b_only_pass": 5}


def test_compare_mcnemar_for_single_binary_runs(tmp_path):
    pytest.importorskip("scipy")
    rows = [{"case": f"c{i}", "condition": "baseline", "passed": i < 2} for i in range(10)]
    rows += [{"case": f"c{i}", "condition": "current", "passed": True} for i in range(10)]
    rep = compare(tmp_path, rows, "--a", "baseline", "--b", "current", "--metric", "passed")
    assert rep["test"].startswith("exact McNemar")
    assert rep["discordant"] == {"a_only_pass": 0, "b_only_pass": 8}
    assert rep["p_value"] == pytest.approx(0.0078, abs=1e-4)  # 2 * 0.5**8


def test_compare_wilcoxon_for_numeric(tmp_path):
    pytest.importorskip("scipy")
    rows = [{"case": f"c{i}", "condition": "baseline", "tokens": 1000 + 10 * i} for i in range(10)]
    rows += [{"case": f"c{i}", "condition": "current", "tokens": 1300 + 12 * i} for i in range(10)]
    rep = compare(tmp_path, rows, "--a", "baseline", "--b", "current", "--metric", "tokens", "--no-higher-is-better")
    assert rep["test"] == "Wilcoxon signed-rank" and rep["p_value"] < 0.01
    assert rep["mean_difference_ci95"][0] > 0 and rep["cohens_dz"] > 0
    assert rep["baseline"]["worst_case"] == {"c9": 1090.0}

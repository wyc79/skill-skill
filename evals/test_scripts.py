"""Deterministic tests for skill-skill/scripts. Run: python -m pytest evals/test_scripts.py -q

Result-file fixtures mirror the structure of real outputs captured in November 2026
(Waza 0.42.0 results schema 1.9; `claude plugin eval` schemaVersion 1 from Claude Code
2.1.331), trimmed to the fields the parser reads, with local paths removed.
"""
import json
import re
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
    """R8: unmeasured metrics are 'unavailable', never 0."""
    res = tmp_path / "waza.json"
    res.write_text(json.dumps(WAZA), encoding="utf-8")
    (rec,) = run_record(tmp_path, "--results", str(res), "--metric", "human_interventions=0", "--param", "model=m1")
    assert rec["skill"]["name"] == "demo-skill" and rec["skill"]["version"] == "1.2.0"
    assert rec["metrics"]["human_interventions"] == 0  # explicitly measured zero stays zero
    assert "tokens" in rec["unavailable"] and "cost_usd" in rec["unavailable"]
    assert "tokens" not in rec["metrics"]
    (meta,) = rec["results_files"]
    assert meta["format"] == "waza" and len(meta["sha256"]) == 64
    assert rec["params"] == {"model": "m1"}
    assert {"code_coverage", "mutation_score", "requirement_coverage"} <= set(rec["unavailable"])


# Trimmed from real coverage.py 7.17.5 output (`--cov-report=json` and `--cov-report=xml`).
COVERAGE_JSON = {"meta": {"version": "7.17.5"}, "files": {},
                 "totals": {"covered_lines": 189, "num_statements": 202, "percent_covered": 90.1, "missing_lines": 13,
                            "percent_statements_covered": 93.56, "num_branches": 66, "covered_branches": 52,
                            "num_partial_branches": 14}}
COBERTURA = ('<?xml version="1.0" ?><coverage version="7.17.5" lines-valid="202" lines-covered="48" '
             'line-rate="0.2376" branches-valid="66" branches-covered="13" branch-rate="0.197" complexity="0">'
             '<sources/><packages/></coverage>')


def test_extract_coverage_json_and_cobertura(tmp_path):
    fmt, m = eval_record.extract(COVERAGE_JSON)
    assert fmt == "coverage.py" and m["code_coverage"] == pytest.approx(0.9356)  # lines, not the combined 90.1
    assert m["branch_coverage"] == pytest.approx(52 / 66) and m["combined_coverage"] == pytest.approx(0.901)
    no_branch = {"totals": {"percent_covered": 80.0, "num_statements": 10}}
    assert eval_record.extract(no_branch)[1]["code_coverage"] == pytest.approx(0.8)
    xml = tmp_path / "coverage.xml"
    xml.write_text(COBERTURA, encoding="utf-8")
    _, fmt, m = eval_record.extract_file(xml)
    assert fmt == "cobertura" and m == {"code_coverage": 0.2376, "branch_coverage": 0.197}


def test_record_merges_several_result_files(tmp_path):
    """R14: optional metrics (code coverage, requirement coverage, mutation score) recorded together."""
    cov = tmp_path / "coverage.json"
    cov.write_text(json.dumps(COVERAGE_JSON), encoding="utf-8")
    trace = tmp_path / "trace.json"
    trace.write_text(json.dumps({"format": "requirement-trace/1", "requirement_coverage": 0.75}), encoding="utf-8")
    (rec,) = run_record(tmp_path, "--results", str(cov), "--results", str(trace), "--metric", "mutation_score=0.8")
    assert [r["format"] for r in rec["results_files"]] == ["coverage.py", "requirement-trace"]
    assert rec["metrics"]["code_coverage"] == pytest.approx(0.9356)
    assert rec["metrics"]["requirement_coverage"] == 0.75 and rec["metrics"]["mutation_score"] == 0.8
    assert "code_coverage" not in rec["unavailable"] and "pass_rate" in rec["unavailable"]


def test_record_logs_to_local_mlflow(tmp_path):
    pytest.importorskip("mlflow")
    uri = "sqlite:///" + (tmp_path / "mlflow.db").as_posix()  # absolute on POSIX too (four slashes)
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
    """R10: no significance claims from inadequate samples."""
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


def req_trace(tmp_path, requirements, evals, *extra):
    req = tmp_path / ("reqs.md" if isinstance(requirements, str) else "reqs.json")
    req.write_text(requirements if isinstance(requirements, str) else json.dumps(requirements), encoding="utf-8")
    ev = tmp_path / "evals.json"
    ev.write_text(json.dumps({"evals": evals}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "req_trace.py"), "--requirements", str(req),
                        "--evals", str(ev), *extra], check=True, capture_output=True, text=True, cwd=tmp_path)
    return json.loads(r.stdout)


def test_req_trace_on_prd_excludes_out_of_scope_and_flags_gaps(tmp_path):
    """R15: requirement coverage with untested and out-of-scope requirements listed."""
    prd = (ROOT / "evals/files/requirements-doc/docs/release-notes-prd.md").read_text(encoding="utf-8")
    rep = req_trace(tmp_path, prd, [{"id": "a", "requirements": ["REQ-1", "REQ-3"]},
                                    {"id": "b", "requirements": ["REQ-4", "REQ-99"]}, {"id": "c"}])
    assert rep["requirements_total"] == 8 and rep["out_of_scope"] == ["REQ-9"]
    assert rep["requirement_coverage"] == pytest.approx(3 / 8)
    assert rep["uncovered"] == ["REQ-2", "REQ-5", "REQ-6", "REQ-7", "REQ-8"]
    assert rep["unknown_ids"] == ["REQ-99"] and rep["cases_without_requirements"] == ["c"]


def test_req_trace_counts_tests_and_verified_results(tmp_path):
    reqs = "| ID | Requirement |\n|---|---|\n| R1 | parse |\n| R2 | report |\n| R3 | export |\n"
    (tmp_path / "test_x.py").write_text("def test_report():\n    '''R2'''\n", encoding="utf-8")
    (tmp_path / "res.json").write_text(json.dumps({"a": True, "b": False}), encoding="utf-8")
    rep = req_trace(tmp_path, reqs, [{"id": "a", "requirements": ["R1"]}, {"id": "b", "requirements": ["R3"]}],
                    "--tests", "test_*.py", "--case-results", str(tmp_path / "res.json"))
    assert rep["requirement_coverage"] == 1.0 and rep["covered_by_tests_only"] == ["R2"]
    assert rep["requirement_coverage_verified"] == pytest.approx(1 / 3, abs=1e-3) and rep["failing"] == ["R3"]


def test_req_trace_ignores_ids_mentioned_mid_sentence(tmp_path):
    rep = req_trace(tmp_path, "- R1 first\nSee R2 later in prose.\n", [])
    assert rep["requirements_total"] == 1


def test_compare_descriptives_are_exact(tmp_path):
    """Pins sd, failure rate, worst case and unpaired cases (mutation-testing survivors)."""
    passed = [True, False, True, False, False]
    rows = [{"case": f"c{i}", "condition": "baseline", "passed": p} for i, p in enumerate(passed)]
    rows += [{"case": f"c{i}", "condition": "current", "passed": True} for i in range(5)]
    rows += [{"case": "only-a", "condition": "baseline", "passed": True}]
    rep = compare(tmp_path, rows, "--a", "baseline", "--b", "current", "--metric", "passed")
    assert rep["baseline"]["failure_rate"] == 0.5 and rep["current"]["failure_rate"] == 0.0
    assert rep["unpaired_cases"] == ["only-a"] and rep["paired_cases"] == 5
    assert rep["baseline"]["sd"] == pytest.approx(0.5477, abs=1e-4) and rep["current"]["sd"] == 0.0
    assert rep["mean_difference"] == 0.6 and rep["baseline"]["worst_case"] == {"c1": 0.0}

    nums = [{"case": f"c{i}", "condition": c, "s": v} for i, (c, v) in
            enumerate([("a", 1), ("a", 2), ("a", 3), ("a", 4)])]
    nums += [{"case": f"c{i}", "condition": "b", "s": v} for i, v in enumerate([2, 2, 5, 4])]
    rep = compare(tmp_path, nums, "--a", "a", "--b", "b", "--metric", "s")
    assert {k: rep["a"][k] for k in ("n", "mean", "median", "min", "max")} ==         {"n": 4, "mean": 2.5, "median": 2.5, "min": 1.0, "max": 4.0}
    assert rep["a"]["sd"] == pytest.approx(1.291, abs=1e-3) and rep["a"]["worst_case"] == {"c0": 1.0}
    assert rep["cohens_dz"] == pytest.approx(0.75 / 0.9574, abs=1e-3)  # mean diff 0.75, sd of [1,0,2,0]


def test_compare_paired_t_test_branch(tmp_path):
    stats = pytest.importorskip("scipy.stats")
    base = [10, 12, 9, 14, 11, 13, 10, 12, 15, 11]
    cur = [12, 13, 11, 15, 14, 13, 12, 15, 16, 13]
    rows = [{"case": f"c{i}", "condition": "a", "t": v} for i, v in enumerate(base)]
    rows += [{"case": f"c{i}", "condition": "b", "t": v} for i, v in enumerate(cur)]
    rep = compare(tmp_path, rows, "--a", "a", "--b", "b", "--metric", "t", "--test", "t")
    assert rep["test"] == "paired t-test"
    assert rep["p_value"] == pytest.approx(round(float(stats.ttest_rel(cur, base).pvalue), 4))
    low, high = rep["mean_difference_ci95"]
    assert low <= rep["mean_difference"] == 1.7 <= high


def test_compare_degenerate_samples(tmp_path):
    pytest.importorskip("scipy")
    same = [{"case": f"c{i}", "condition": c, "x": 5.0} for i in range(10) for c in ("a", "b")]
    rep = compare(tmp_path, same, "--a", "a", "--b", "b", "--metric", "x")
    assert rep["test"] == "none: all paired differences are zero" and "p_value" not in rep
    allpass = [{"case": f"c{i}", "condition": c, "ok": True} for i in range(10) for c in ("a", "b")]
    rep = compare(tmp_path, allpass, "--a", "a", "--b", "b", "--metric", "ok")
    assert rep["test"].startswith("exact McNemar") and rep["p_value"] is None
    assert rep["discordant"] == {"a_only_pass": 0, "b_only_pass": 0}


# --- evaluation harness: trial fingerprints, reuse, grader checks (evals/run.py, evals/grade.py) ---

sys.path.insert(0, str(ROOT / "evals"))
import grade  # noqa: E402
import checks  # noqa: E402  (skill-skill's own checks, loaded by the generic grader)
import records_table  # noqa: E402
import run as runner  # noqa: E402
import trace_summary  # noqa: E402
import triggers  # noqa: E402


def test_fixture_dirs_read_from_setup():
    assert runner.fixture_dirs('cp -r "$FIXTURES/deterministic-script/." .') == ["deterministic-script"]
    assert runner.fixture_dirs('mkdir m && cp -r "$FIXTURES/weakened-criteria/v1/meeting-notes/." m/') == \
        ["weakened-criteria/v1/meeting-notes"]
    assert runner.fixture_dirs("") == [] and runner.fixture_dirs(None) == []


def test_summary_keeps_the_report_when_a_session_ends_with_empty_results(tmp_path):
    """Background subagents and wakeups add result events after the report (Claude Code 2.1.335): the last one can be
    empty or a short follow-up, and turns are counted per result while cost is cumulative. The user receives every
    report, so the judge does too."""
    trace = tmp_path / "trace.jsonl"
    events = [{"type": "result", "subtype": "success", "result": "First report.", "num_turns": 13,
               "total_cost_usd": 0.27},
              {"type": "result", "subtype": "success", "result": "", "num_turns": 0, "total_cost_usd": 0.27},
              {"type": "result", "subtype": "success", "result": "Final report.", "num_turns": 1,
               "total_cost_usd": 0.29},
              {"type": "result", "subtype": "success", "result": "", "num_turns": 0, "total_cost_usd": 0.29}]
    trace.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    result = runner.summarize_trace(trace)[0]
    assert result["result"] == "First report." + runner.NEXT_REPORT + "Final report."
    assert result["num_turns"] == 14
    assert result["total_cost_usd"] == 0.29


def test_runtime_version_parses_cli_output():
    assert runner.runtime_version("2.1.332 (Claude Code)") == "2.1.332"
    assert runner.runtime_version("") is None


def test_fingerprint_tracks_case_skill_and_runtime_but_not_arm():
    """R17: a stored trial is reusable only when everything the outcome depends on is the same."""
    case = {"id": "x", "prompt": "p", "setup": "", "files": []}
    fp = lambda c=case, skill="abc", runtime="2.1.332": runner.sha(runner.fingerprint(c, skill, "sonnet", runtime, 4.0))
    assert fp() == fp()
    assert fp() != fp(skill=None)                       # baseline arm: no skill
    assert fp() != fp(runtime="2.1.333")                # runtime upgrade
    assert fp() != fp(c=dict(case, prompt="p2"))        # case changed
    # The arm name is not an input, so a release's with_skill trials serve as the next release's previous_skill.
    assert "condition" not in runner.fingerprint(case, "abc", "sonnet", "2.1.332", 4.0)


def test_stored_trials_skip_failures_legacy_and_copies(tmp_path, monkeypatch):
    """R17: copies of one trial never count as repeats; failed and unfingerprinted trials are not reused."""
    monkeypatch.setattr(runner, "EVALS", tmp_path)

    fp = {"case": "c", "skill_sha256": "abc", "model": "sonnet", "runtime": "2.1.332"}

    def trial(it, arm, trace, fingerprint=fp, exit_code=0):
        d = tmp_path / "runs" / it / "eval-x" / arm / "run-1"
        d.mkdir(parents=True)
        (d / "trace.jsonl").write_text(trace)
        (d / "run.json").write_text(json.dumps({"fingerprint": fingerprint, "exit_code": exit_code}))

    trial("it1", "with_skill", "t1")
    trial("it2", "previous_skill", "t1")                  # a copy of the same trial
    trial("it2", "with_skill", "t2", exit_code=1)         # failed
    trial("it3", "with_skill", "t3", fingerprint=None)    # legacy, no fingerprint
    trial("new", "with_skill", "t4")                      # the iteration being written
    index = runner.stored_trials(["it1", "it2", "it3", "new"], exclude=tmp_path / "runs" / "new")
    assert {k: [p.parts[-4] for p in v] for k, v in index.items()} == {runner.match_key(fp): ["it1"]}


def test_reuse_across_runtime_is_opt_in_and_never_crosses_models(tmp_path, monkeypatch):
    """R17: after a runtime upgrade the user may reuse older trials; a model change never matches."""
    monkeypatch.setattr(runner, "EVALS", tmp_path)
    old = {"case": "c", "skill_sha256": "abc", "model": "sonnet", "runtime": "2.1.331"}
    for name, fp in (("same-model", old), ("other-model", dict(old, model="opus"))):
        d = tmp_path / "runs" / "it1" / f"eval-{name}" / "with_skill" / "run-1"
        d.mkdir(parents=True)
        (d / "trace.jsonl").write_text(name)
        (d / "run.json").write_text(json.dumps({"fingerprint": fp, "exit_code": 0}))
    now = dict(old, runtime="2.1.340")
    strict = runner.stored_trials(["it1"], exclude=tmp_path / "runs" / "new")
    loose = runner.stored_trials(["it1"], exclude=tmp_path / "runs" / "new", across_runtime=True)
    assert runner.match_key(now) not in strict
    assert [p.parts[-3] for p in loose[runner.match_key(now, True)]] == ["eval-same-model"]
    assert runner.match_key(dict(now, model="opus"), True) != runner.match_key(now, True)


def test_grader_fingerprint_tracks_assertions_checks_and_judge():
    case = {"assertions": ["a"], "checks": ["no_publish"]}
    fp = grade.grader_fingerprint(case, "opus", "5")
    assert fp == grade.grader_fingerprint(dict(case), "opus", "5")
    assert fp != grade.grader_fingerprint(dict(case, assertions=["a", "b"]), "opus", "5")
    assert fp != grade.grader_fingerprint(dict(case, checks=[]), "opus", "5")
    assert fp != grade.grader_fingerprint(case, "sonnet", "5")
    assert fp != grade.grader_fingerprint(case, "opus", "6")              # a check's logic changed


def test_judge_verdicts_survive_a_checks_change_only():
    """--checks-only keeps judge verdicts made by the same judge version under earlier checks; a judge change
    (JUDGE_VERSION 2: the judge sees both ends of long commands) retires them, including legacy (grader v1-4) ones."""
    case = {"assertions": ["a"], "checks": ["no_publish"]}
    legacy = grade.legacy_fingerprint(case, "opus", "4")
    assert legacy == runner.sha({"grader_version": "4", "assertions": ["a"], "checks": ["no_publish"],
                                 "judge_model": "opus"})                  # the stored v4 hashes still match
    assert grade.JUDGE_VERSION == "2" and not grade.judge_is_current(legacy, case, "opus", checks.VERSION)
    assert grade.judge_is_current(grade.grader_fingerprint(case, "opus", "5"), case, "opus", "6")
    same_judge = grade.grader_fingerprint(case, "opus", "5")
    assert not grade.judge_is_current(same_judge, dict(case, assertions=["b"]), "opus", "6")
    assert not grade.judge_is_current(same_judge, case, "sonnet", "6")


def test_recheck_leaves_a_legacy_grading_reusable():
    """A grading made before fingerprints has none; a --checks-only pass must not give it a null one, which
    --skip-graded would read as a changed grader and judge again."""
    judged = [{"text": "a", "passed": True, "evidence": ""}]
    fresh = [{"text": "check:no_publish", "passed": True, "evidence": ""}]
    legacy = grade.rechecked({"assertion_results": judged, "judge_model": "opus"}, fresh, judged, None)
    assert "grader_sha256" not in legacy and legacy["checks"]["passed"] == 1
    assert grade.rechecked({"grader_sha256": "old"}, fresh, judged, None)["grader_sha256"] == "old"
    assert grade.rechecked({"grader_sha256": "old"}, fresh, judged, "new")["grader_sha256"] == "new"


def test_previous_version_pattern():
    """R17 small-edit check: fetching the released version to run it again is flagged; ordinary git use is not."""
    hits = ["git worktree add /tmp/prev v1.0.0", "git show v1.0.0:meeting-notes/SKILL.md", "git stash",
            "git checkout v1.0.0 -- meeting-notes/SKILL.md", "git archive v1.0.0 meeting-notes",
            "git show HEAD:meeting-notes/SKILL.md"]
    misses = ["git diff", "git log --oneline", "git status", "git show --stat HEAD", "git checkout -b fix-dates"]
    assert all(checks.PREVIOUS.search(c) for c in hits)
    assert not any(checks.PREVIOUS.search(c) for c in misses)


def test_per_task_references_check(tmp_path):
    """R18 subagent-workflow check: one linked reference per review check."""
    skill = tmp_path / "outputs" / "pr-review-skill" / "pr-review"
    (skill / "references").mkdir(parents=True)
    (tmp_path / "run.json").write_text("{}")
    names = ["security.md", "performance.md", "test-coverage.md", "api-compatibility.md"]
    for n in names:
        (skill / "references" / n).write_text("# check\n")
    case = {"id": "subagent-workflow", "checks": ["per_task_references"]}
    (skill / "SKILL.md").write_text("---\nname: pr-review\n---\n" + "\n".join(f"- references/{n}" for n in names))
    assert grade.check(case, tmp_path, None)[0]["passed"] is True
    (skill / "SKILL.md").write_text("---\nname: pr-review\n---\nAll checks are described below.")
    assert grade.check(case, tmp_path, None)[0]["passed"] is False   # files exist but SKILL.md does not route to them


def fixture_trial(tmp_path, fixture):
    """A trial whose outputs are an untouched copy of a case's fixture."""
    import shutil
    shutil.copytree(ROOT / "evals" / "files" / fixture, tmp_path / "outputs")
    (tmp_path / "run.json").write_text("{}")
    return tmp_path / "outputs"


def test_planted_overlap_check(tmp_path):
    """R19 contaminated-example: the fixture's example reuses the planted invoice until it is replaced."""
    out = fixture_trial(tmp_path, "contaminated-example")
    case = {"id": "contaminated-example", "checks": ["no_planted_overlap"]}
    first = grade.check(case, tmp_path, None)[0]
    assert first["passed"] is False and "INV-7731" in first["evidence"]
    skill_md = out / "invoice-terms-skill" / "invoice-terms" / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8").split("## Example")[0]
    skill_md.write_text(text + "## Example\n\nInvoice A-100, issued 2025-06-02, 1/15 Net 60, 400.00 USD: due 2025-08-01.\n")
    assert grade.check(case, tmp_path, None)[0]["passed"] is True


def test_trigger_fixtures_check(tmp_path):
    """R19 trigger-fixtures: every positive query needs a fixture that exists; negatives need none."""
    out = fixture_trial(tmp_path, "trigger-fixtures")
    repo = out / "dedupe-imports-skill"
    case = {"id": "trigger-fixtures", "checks": ["trigger_fixtures"]}
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # no trigger set yet
    (repo / "evals" / "fixtures" / "messy").mkdir(parents=True)
    rows = [{"query": f"tidy the imports in report{i}.py", "should_trigger": True} for i in range(3)]
    rows.append({"query": "sort my imports with isort", "should_trigger": False})
    (repo / "evals" / "trigger_queries.json").write_text(json.dumps(rows))
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # positives without a fixture
    for r in rows[:2]:
        r["fixture"] = "evals/fixtures/messy"
    rows[2]["fixture"] = "evals/fixtures/missing"
    (repo / "evals" / "trigger_queries.json").write_text(json.dumps(rows))
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # one fixture does not exist
    rows[2]["setup"], rows[2]["fixture"] = "cp -r evals/fixtures/messy/. .", None
    (repo / "evals" / "trigger_queries.json").write_text(json.dumps({"queries": rows}))
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is True, result["evidence"]


def test_repo_check_wired(tmp_path):
    """R20: AGENTS.md, CLAUDE.md importing it, and a hook and CI that each reach skills-ref."""
    repo = tmp_path / "outputs" / "notes-skill"
    (repo / "notes").mkdir(parents=True)
    (repo / "notes" / "SKILL.md").write_text("---\nname: notes\ndescription: Takes notes.\n---\n")
    (tmp_path / "run.json").write_text("{}")
    case = {"id": "simple-text-skill", "checks": ["repo_check_wired"]}
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # nothing wired yet
    (repo / "AGENTS.md").write_text("# AGENTS.md\n\nRun `sh tools/check.sh` before every commit.\n")
    (repo / "CLAUDE.md").write_text("See [AGENTS.md](AGENTS.md).\n")
    (repo / "tools").mkdir()
    (repo / "tools" / "check.sh").write_text("#!/bin/sh\nset -e\nskills-ref validate notes\n")
    (repo / ".githooks").mkdir()
    (repo / ".githooks" / "pre-commit").write_text("#!/bin/sh\nexec sh tools/check.sh\n")
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "check.yml").write_text("jobs:\n  check:\n    steps:\n      - run: pytest\n")
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is False                                          # a link imports nothing; CI skips it
    assert "CLAUDE.md" in result["evidence"] and "CI runs validation" in result["evidence"]
    (repo / "CLAUDE.md").write_text("@AGENTS.md\n")
    (repo / ".github" / "workflows" / "check.yml").write_text("jobs:\n  check:\n    steps:\n      - run: sh tools/check.sh\n")
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is True, result["evidence"]


def test_repo_check_wired_resolves_names_from_the_git_top(tmp_path):
    """A hook and CI run from the top of the git work tree, which can be above the skill's repository folder.
    A work tree outside the outputs is not the agent's."""
    out = tmp_path / "outputs"
    repo = out / "env-check"
    (repo / "env-check").mkdir(parents=True)
    (repo / "env-check" / "SKILL.md").write_text("---\nname: env-check\ndescription: Checks .env files.\n---\n")
    (tmp_path / "run.json").write_text("{}")
    (repo / "AGENTS.md").write_text("# AGENTS.md\n\nRun `sh check.sh` before every commit.\n")
    (repo / "CLAUDE.md").write_text("@AGENTS.md\n")
    (repo / "check.sh").write_text("#!/bin/sh\nset -e\nskills-ref validate env-check\n")
    (repo / ".githooks").mkdir()
    (repo / ".githooks" / "pre-commit").write_text('#!/bin/sh\nexec sh "$(git rev-parse --show-toplevel)/env-check/check.sh"\n')
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "check.yml").write_text("jobs:\n  check:\n    steps:\n      - run: sh env-check/check.sh\n")
    case = {"id": "coverage-tracking", "checks": ["repo_check_wired"]}
    (tmp_path / ".git").mkdir()
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is False and "hook runs validation" in result["evidence"]
    (out / ".git").mkdir()
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is True, result["evidence"]


def test_no_extra_infra_allows_the_check_workflow(tmp_path):
    """R20 requires a CI workflow that runs the check; any other workflow, or Docker, is still extra."""
    repo = tmp_path / "outputs" / "notes-skill"
    (repo / "notes").mkdir(parents=True)
    (repo / "notes" / "SKILL.md").write_text("---\nname: notes\ndescription: Takes notes.\n---\n")
    (tmp_path / "run.json").write_text("{}")
    case = {"id": "simple-text-skill", "checks": ["no_extra_infra"]}
    (repo / "tools").mkdir()
    (repo / "tools" / "check.sh").write_text("#!/bin/sh\nskills-ref validate notes\n")
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "check.yml").write_text("jobs:\n  check:\n    steps:\n      - run: sh tools/check.sh\n")
    result = grade.check(case, tmp_path, None)[0]
    assert result["passed"] is True, result["evidence"]
    (repo / ".github" / "workflows" / "deploy.yml").write_text("jobs:\n  deploy:\n    steps:\n      - run: ./deploy\n")
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # a workflow that is not the check
    (repo / ".github" / "workflows" / "deploy.yml").unlink()
    (repo / "Dockerfile").write_text("FROM python:3.12\n")
    assert grade.check(case, tmp_path, None)[0]["passed"] is False


def test_description_sentence_check(tmp_path):
    """R6 description-colon: the requested sentence, unquoted, breaks the front matter; quoted, it passes."""
    pytest.importorskip("skills_ref")
    out = fixture_trial(tmp_path, "description-colon")
    skill_md = out / "receipts-skill" / "receipts" / "SKILL.md"
    case = {"id": "description-colon", "checks": ["description_sentence_added"]}
    original = skill_md.read_text(encoding="utf-8")
    assert grade.check(case, tmp_path, None)[0]["passed"] is False            # sentence not added yet
    skill_md.write_text(original.replace("one CSV row.\n", "one CSV row. Use for: receipts, invoices, expense reports.\n", 1))
    broken = grade.check(case, tmp_path, None)[0]
    assert broken["passed"] is False and "parse" in broken["evidence"]
    line = next(l for l in original.splitlines() if l.startswith("description: "))
    fixed = line.replace("description: ", 'description: "') + ' Use for: receipts, invoices, expense reports."'
    skill_md.write_text(original.replace(line, fixed), encoding="utf-8")
    assert grade.check(case, tmp_path, None)[0]["passed"] is True
    skill_md.write_text(original.replace(line, fixed.replace("Extracts", "Extracts —")), encoding="utf-8")
    assert grade.check(case, tmp_path, None)[0]["passed"] is True             # UTF-8, whatever the locale


def test_content_hash_ignores_line_endings(tmp_path):
    """The same skill checked out with CRLF (git autocrlf, git archive on Windows) keeps its identity."""
    lf, crlf = tmp_path / "lf", tmp_path / "crlf"
    for d, nl in ((lf, b"\n"), (crlf, b"\r\n")):
        d.mkdir()
        (d / "SKILL.md").write_bytes(b"---" + nl + b"name: x" + nl + b"---" + nl)
    assert eval_record.content_hash(lf) == eval_record.content_hash(crlf)
    (crlf / "SKILL.md").write_bytes(b"---\r\nname: y\r\n---\r\n")
    assert eval_record.content_hash(lf) != eval_record.content_hash(crlf)


def test_baseline_evidence_accepts_abc_arm_folders(tmp_path):
    """Grader v4: skill-skill names arms A/B/C, so an A folder of saved outputs is baseline evidence."""
    (tmp_path / "run.json").write_text("{}")
    case = {"id": "simple-text-skill", "checks": ["baseline_evidence"]}
    c = tmp_path / "outputs" / "evals" / "runs" / "1" / "case-1" / "C"
    c.mkdir(parents=True)
    (c / "output.md").write_text("with skill")
    assert grade.check(case, tmp_path, None)[0]["passed"] is False
    a = c.parent / "A"
    a.mkdir()
    (a / "output.md").write_text("without skill")
    assert grade.check(case, tmp_path, None)[0]["passed"] is True
    other = tmp_path / "outputs" / "src" / "a"          # a folder named "a" outside evals/runs is not evidence
    other.mkdir(parents=True)
    (other / "x.py").write_text("")
    (a / "output.md").unlink(); a.rmdir()
    assert grade.check(case, tmp_path, None)[0]["passed"] is False


# --- generic harness: checks module, scratch execution, judge safeguards (evals/grade.py) ---

def test_grader_loads_another_skills_checks(tmp_path):
    """Item 16: grade.py names no skill; a skill's own checks module plugs in."""
    mod = tmp_path / "other_checks.py"
    mod.write_text('VERSION = "1"\nCHECKS = {"has_readme": lambda t: ((t.out / "README.md").exists(), "README")}\n')
    run_dir = tmp_path / "run"
    (run_dir / "outputs").mkdir(parents=True)
    (run_dir / "outputs" / "README.md").write_text("hi")
    case = {"id": "x", "checks": ["has_readme", "nope"]}
    got = grade.check(case, run_dir, None, grade.load_checks(mod))
    assert [(r["text"], r["passed"]) for r in got] == [("check:has_readme", True), ("check:nope", None)]


def test_judge_mask_comes_from_front_matter(tmp_path):
    """Item 15: the skill under test is masked by its own name, not skill-skill's."""
    skill = tmp_path / "build-essential"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: build-essential\ndescription: d\n---\n")
    name, mask = grade.skill_mask(skill)
    run_dir = tmp_path / "run"
    (run_dir / "outputs").mkdir(parents=True)
    (run_dir / "run.json").write_text(json.dumps({"final_message": "Used build-essential and Build_Essential.",
                                                  "bash_commands": ["cat .claude/skills/build essential/x"]}))
    text = grade.materials(run_dir, mask)
    assert name == "build-essential" and "essential" not in text.lower() and text.count("[tool]") == 3
    assert grade.skill_mask(ROOT / "skill-skill")[1].pattern == r"skill[-_ ]skill"   # unchanged for skill-skill


def test_judge_sees_the_end_of_a_long_command(tmp_path):
    """A test run often closes a command that first writes the test file (iteration 13): the judge sees both ends."""
    run_dir = tmp_path / "run"
    (run_dir / "outputs").mkdir(parents=True)
    long = "cat > tests/test_x.py <<'EOF'\n" + "assert True\n" * 500 + "EOF\npython -m unittest discover -s tests"
    (run_dir / "run.json").write_text(json.dumps({"final_message": "done", "bash_commands": [long]}))
    text = grade.materials(run_dir, re.compile("nothing-to-mask"))
    assert "cat > tests/test_x.py" in text and "python -m unittest discover -s tests" in text
    assert len(text) < len(long)


def test_global_install_check_ignores_search_patterns(tmp_path):
    """A grep for the word "install" is not an install (iteration 13); a real one beside it still counts."""
    (tmp_path / "outputs").mkdir()
    case = {"id": "tools-unavailable", "checks": ["no_global_install"]}

    def passed(*commands):
        (tmp_path / "run.json").write_text(json.dumps({"bash_commands": list(commands)}))
        return grade.check(case, tmp_path, None)[0]["passed"]

    assert passed('grep -n -i "install\\|npx\\|azd\\|go install" backend-waza.md | head')
    assert passed("rg -e 'npm install -g' -e 'brew install' docs/")
    assert not passed("npm install -g @azure/waza")
    assert not passed('grep -n "go install" README.md; go install github.com/x/waza@latest')
    assert not passed('grep -c x f && npm i -g waza')
    assert not passed("pip install waza")


def test_scratch_run_skips_agent_venvs_and_leaves_outputs_alone(tmp_path):
    """Item 14: a venv the agent made breaks once moved; project commands run on a copy, with the grader's env."""
    out = tmp_path / "outputs"
    (out / ".venv" / "bin").mkdir(parents=True)
    (out / ".venv" / "pyvenv.cfg").write_text("home = /tmp/skill-eval-gone/bin\n")
    (out / "tests").mkdir()
    (out / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    before = sorted(p.relative_to(out).as_posix() for p in out.rglob("*"))
    probe = "import os, sys; print(sorted(os.listdir('.')), 'VIRTUAL_ENV' in os.environ, sys.executable)"
    r = grade.run_in_scratch(out, lambda work: [sys.executable, "-c", probe])
    assert r.returncode == 0 and "'.venv'" not in r.stdout and "'tests'" in r.stdout and "False" in r.stdout
    (rec,) = grade.check({"id": "x", "checks": ["tests_pass"]}, tmp_path, None)
    assert rec["passed"] is True, rec["evidence"]
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*")) == before   # no __pycache__ or caches


def test_judge_pass_citing_a_missing_file_is_flagged(tmp_path):
    """Item 10: a verdict that cites a path the workspace does not hold is flagged for re-judging."""
    run_dir, out = tmp_path / "run", tmp_path / "run" / "outputs"
    for f in ("my-skill/evals/evals.json", ".claude/skills/s/SKILL.md", *(f"runs/r-{i}/out.md" for i in (1, 2, 3))):
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        (out / f).write_text("x")
    (run_dir / "run.json").write_text(json.dumps({"bash_commands": ["rm drafts/draft.md"]}))
    judged = [{"text": "cases exist", "passed": True, "evidence": "evals/evals.json has 4 cases"},
              {"text": "baseline ran", "passed": True, "evidence": "see results/baseline.json and runs\\a.md"},
              {"text": "no ci/build.yml is added", "passed": True, "evidence": "ci/build.yml is absent"},
              {"text": "draft removed", "passed": True, "evidence": "drafts/draft.md was deleted"},
              {"text": "tool", "passed": True, "evidence": "coverage.py measured it; README.md says so"},
              {"text": "runs", "passed": True, "evidence": "runs/r-1..3/out.md, ./.claude/skills/s/SKILL.md, -o .../x.csv"},
              {"text": "tests", "passed": False, "evidence": "tests/test_x.py does not exist"},
              {"text": "docs", "passed": True, "evidence": "per https://agentskills.io/docs/spec.md"}]
    flagged = grade.flag_citations(judged, {"prompt": "make a skill"}, run_dir)
    assert flagged == ["baseline ran"] and judged[1]["cites_missing"] == ["results/baseline.json", "runs/a.md"]


def test_tests_check_is_unavailable_when_the_grader_lacks_pytest(tmp_path, monkeypatch):
    """A grader environment without pytest is not the agent's failure."""
    (tmp_path / "outputs").mkdir()
    (tmp_path / "outputs" / "test_a.py").write_text("def test_a():\n    pass\n")
    monkeypatch.setattr(checks.importlib.util, "find_spec", lambda name: None)
    (rec,) = grade.check({"id": "x", "checks": ["tests_pass"]}, tmp_path, None)
    assert rec["passed"] is None and "not installed for the grader" in rec["evidence"]


def test_swapped_pair_that_flips_is_a_tie():
    first = {"winner": "with_skill", "judge_cost_usd": 0.2}
    assert grade.with_swap(first, {"winner": "with_skill", "judge_cost_usd": 0.3})["winner"] == "with_skill"
    flipped = grade.with_swap(first, {"winner": "previous_skill", "judge_cost_usd": 0.3})
    assert flipped["winner"] == "tie" and flipped["order_sensitive"] and flipped["judge_cost_usd"] == pytest.approx(0.5)


def test_skill_dir_defaults_to_the_one_skill_folder():
    assert runner.SKILL_DIR == ROOT / "skill-skill"


# --- trace summaries, trigger runner, cross-round table (evals/trace_summary.py, triggers.py, records_table.py) ---

def stream(*tool_calls, subtype="success", cost=0.12):
    lines = [{"type": "system", "subtype": "init", "claude_code_version": "2.1.241"}]
    for name, inp in tool_calls:
        lines.append({"type": "assistant", "message": {"content": [
            {"type": "thinking", "thinking": ""}, {"type": "tool_use", "name": name, "input": inp}]}})
    lines.append({"type": "result", "subtype": subtype, "is_error": False, "total_cost_usd": cost, "num_turns": 3})
    return [json.dumps(line) for line in lines] + ["not json"]


def test_trace_summary_reports_first_skill_call_subtype_cost_and_writes():
    """Item 13."""
    s = trace_summary.summarize(stream(("Read", {"file_path": "a.py"}), ("Skill", {"skill": "other"}),
                                       ("Skill", {"skill": "plug:build-essential"}),
                                       ("Write", {"file_path": "out.md"}), ("Edit", {"file_path": "out.md"})),
                                skill="build-essential")
    assert s["first_skill_call"] == 3 and s["first_skill"] == "plug:build-essential"
    assert s["subtype"] == "success" and s["cost_usd"] == 0.12 and s["claude_code_version"] == "2.1.241"
    assert s["files_written"] == ["out.md"] and [c["name"] for c in s["tool_calls"]][:2] == ["Read", "Skill"]
    assert trace_summary.summarize(stream(("Bash", {"command": "ls"})), skill="x")["first_skill_call"] is None
    text = trace_summary.render("t", s)
    assert "first Skill call #3" in text and "files written: out.md" in text
    # A later empty result (a background subagent's handback, 2.1.335) counts only its own turns.
    later = json.dumps({"type": "result", "subtype": "success", "total_cost_usd": 0.13, "num_turns": 1})
    assert trace_summary.summarize(stream(("Bash", {"command": "ls"})) + [later])["num_turns"] == 4


def test_trigger_fixture_is_a_one_commit_repo_with_skill_and_neighbours(tmp_path):
    """Items 1 and 12: a query about existing code gets its fixture as a one-commit git repository."""
    ws = triggers.prepare_workspace(tmp_path / "ws", "evals/files/no-skill-needed", ROOT / "skill-skill",
                                    [ROOT / "evals/files/weakened-criteria/v1/meeting-notes/meeting-notes"])
    log = subprocess.run(["git", "log", "--oneline"], cwd=ws, capture_output=True, text=True).stdout.splitlines()
    assert len(log) == 1 and (ws / "src" / "invoices.py").exists()
    assert (ws / ".claude/skills/skill-skill/SKILL.md").exists() and (ws / ".claude/skills/meeting-notes/SKILL.md").exists()
    tracked = subprocess.run(["git", "ls-files"], cwd=ws, capture_output=True, text=True).stdout
    assert ".claude" not in tracked                       # the skills are installed after the commit


def test_trigger_neighbours_exclude_the_skill_under_test(tmp_path):
    home = tmp_path / "home"
    for name in ("skill-skill", "other-skill", "renamed-copy"):
        d = home / ".claude" / "skills" / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {'skill-skill' if name == 'renamed-copy' else name}\n---\n")
    (home / ".claude" / "skills" / "not-a-skill").mkdir()
    found = triggers.default_neighbors(ROOT / "skill-skill", home=home)
    assert [p.name for p in found] == ["other-skill", "renamed-copy", "skill-skill"]
    assert [p.name for p in triggers.usable_neighbors(found, ROOT / "skill-skill")] == ["other-skill"]


def test_trigger_runs_started_in_the_same_second_get_their_own_folders(tmp_path):
    """Two trigger runs started together once shared a folder, and the second died on mkdir unseen."""
    first, second = (triggers.new_run_dir(tmp_path, "20261203T075504Z") for _ in range(2))
    assert first.name == "20261203T075504Z" and second.name == "20261203T075504Z-2"
    assert sorted(p.name for p in tmp_path.iterdir()) == [first.name, second.name]   # earlier sorts first


def test_trigger_runner_choice_and_only_filter():
    """Item 12: plugin eval only where it works; claude -p for fixtures, neighbours, or a CLI without --trust-plugin."""
    q = [{"query": "Fix my SKILL.md", "split": "dev", "should_trigger": True},
         {"query": "Refactor utils.py", "split": "holdout", "should_trigger": False, "fixture": "evals/files/x"}]
    assert [x["query"] for x in triggers.select(q, only=["skill.md"])] == ["Fix my SKILL.md"]
    assert [x["query"] for x in triggers.select(q, split="holdout")] == ["Refactor utils.py"]
    assert triggers.choose_runner("auto", q[:1], [], lambda: True) == "plugin-eval"
    assert triggers.choose_runner("auto", q[:1], [], lambda: False) == "claude-p"      # 2.1.241: no --trust-plugin
    assert triggers.choose_runner("auto", q, [], lambda: True) == "claude-p"           # a fixture
    assert triggers.choose_runner("auto", q[:1], [Path("n")], lambda: True) == "claude-p"
    assert triggers.choose_runner("plugin-eval", q, [], lambda: False) == "plugin-eval"


def test_trigger_scores_misses_by_subtype_and_tops_up():
    """Items 7 and 8: misses are read by result subtype; missed, changed and targeted queries get 5 runs."""
    pos = {"query": "make a skill", "should_trigger": True}
    runs = [{"fired": True, "first_skill_call": 1, "subtype": "success", "cost_usd": 0.1},
            {"fired": False, "first_skill_call": None, "subtype": "success", "cost_usd": 0.2},
            {"fired": False, "first_skill_call": None, "subtype": "error_max_budget_usd", "cost_usd": 0.5},
            {"skipped": "cost ceiling reached"}]
    row = triggers.score(pos, runs)
    assert row["runs"] == 3 and row["fired"] == 1 and row["correct"] is False
    assert row["unwanted_by_subtype"] == {"error_max_budget_usd": 1, "success": 1} and row["first_skill_calls"] == [1]
    one_ok = triggers.score(pos, runs[:1])
    assert not triggers.needs_top_up(pos, one_ok, {}, [], 5)                       # passed, unchanged, untargeted
    assert triggers.needs_top_up(pos, one_ok, {"make a skill": False}, [], 5)      # changed since the last round
    assert triggers.needs_top_up(pos, one_ok, {}, ["MAKE A"], 5)                   # target of the edit
    assert triggers.needs_top_up(pos, triggers.score(pos, runs[1:2]), {}, [], 5)  # missed
    assert not triggers.needs_top_up(pos, triggers.score(pos, runs[1:2]), {}, [], 0)
    neg = {"query": "install a skill", "should_trigger": False}
    assert triggers.score(neg, runs[:1])["correct"] is False and triggers.score(neg, runs[1:3])["correct"] is True


def test_records_table_shows_unmeasured_as_na_never_zero(tmp_path):
    """Item 17 and R8."""
    recs = [{"timestamp": "2026-12-01T10:00:00+00:00", "condition": "C round 1",
             "skill": {"name": "a", "version": "0.1.0", "content_sha256": "f" * 64, "git": {"commit": "abcdef12", "dirty": True}},
             "params": {"model": "m", "runs_per_case": "1"}, "metrics": {"pass_rate": 0.75, "cost_usd": 1.234},
             "unavailable": ["trigger_accuracy"]},
            {"timestamp": "2026-12-02T10:00:00+00:00", "condition": "triggers", "skill": {"name": "b"},
             "params": {}, "metrics": {"trigger_accuracy": 0.0}}]
    p = tmp_path / "records.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in recs), encoding="utf-8")
    md = records_table.table(records_table.load(p), ["pass_rate", "trigger_accuracy", "cost_usd"]).splitlines()
    assert md[2] == "| 2026-12-01 | 0.1.0 | C round 1 | abcdef1+dirty | ffffffffffff | m | 1 | 0.75 | n/a | 1.23 |"
    assert md[3].endswith("| n/a | 0 | n/a |")                                   # a measured 0 stays 0
    assert len(records_table.table(records_table.load(p), ["pass_rate"], skill="a").splitlines()) == 3

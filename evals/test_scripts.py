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
import run as runner  # noqa: E402


def test_fixture_dirs_read_from_setup():
    assert runner.fixture_dirs('cp -r "$FIXTURES/deterministic-script/." .') == ["deterministic-script"]
    assert runner.fixture_dirs('mkdir m && cp -r "$FIXTURES/weakened-criteria/v1/meeting-notes/." m/') == \
        ["weakened-criteria/v1/meeting-notes"]
    assert runner.fixture_dirs("") == [] and runner.fixture_dirs(None) == []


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
    fp = grade.grader_fingerprint(case, "opus")
    assert fp == grade.grader_fingerprint(dict(case), "opus")
    assert fp != grade.grader_fingerprint(dict(case, assertions=["a", "b"]), "opus")
    assert fp != grade.grader_fingerprint(dict(case, checks=[]), "opus")
    assert fp != grade.grader_fingerprint(case, "sonnet")


def test_previous_version_pattern():
    """R17 small-edit check: fetching the released version to run it again is flagged; ordinary git use is not."""
    hits = ["git worktree add /tmp/prev v1.0.0", "git show v1.0.0:meeting-notes/SKILL.md", "git stash",
            "git checkout v1.0.0 -- meeting-notes/SKILL.md", "git archive v1.0.0 meeting-notes",
            "git show HEAD:meeting-notes/SKILL.md"]
    misses = ["git diff", "git log --oneline", "git status", "git show --stat HEAD", "git checkout -b fix-dates"]
    assert all(grade.PREVIOUS.search(c) for c in hits)
    assert not any(grade.PREVIOUS.search(c) for c in misses)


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

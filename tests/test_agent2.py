import copy
import json
import os
from pathlib import Path

import pytest

from agent1.core import atomic_json, load_json, review_candidate, export_run, Agent1Error
from agent2.core import Agent2Error, compare, execute, identifier, local, trace_report, verify_case
from tools.demo_agent2 import prepare


def test_stateless_binding_cannot_ignore_state_or_inputs(tmp_path):
    from agent2.core import bind_case
    suite, config = prepare(tmp_path)
    test, cfg = load_json(suite)["tests"][0], load_json(config)
    assert bind_case(test, cfg)[1] == ["1", "1", "0"]
    for field, value in [("initial_state", {"armed": True}), ("expected_state_transitions", ["armed -> disarmed"])]:
        changed = copy.deepcopy(test)
        changed[field] = value
        with pytest.raises(Agent2Error, match="Stateful"):
            bind_case(changed, cfg)
    changed = copy.deepcopy(test)
    changed["test_inputs"].append({"name": "ignored", "value": 42, "justification": "test"})
    with pytest.raises(Agent2Error, match="exactly"):
        bind_case(changed, cfg)
    changed = copy.deepcopy(test)
    changed["test_inputs"][0]["value"] = []
    with pytest.raises(Agent2Error, match="Empty"):
        bind_case(changed, cfg)


def test_all_blocked_tests_never_invoke_compiler(tmp_path, monkeypatch):
    import agent2.core as core
    suite, config = prepare(tmp_path)
    data = load_json(suite)
    for test in data["tests"]:
        test["review_status"] = "pending"
    atomic_json(suite, data)
    monkeypatch.setattr(core, "tools", lambda _: {n: n for n in ("clang++", "llvm-profdata", "llvm-cov")})
    calls = []
    def version_only(argv, *args, **kwargs):
        calls.append(argv)
        assert argv[1:] == ["--version"]
        return "LLVM version 23.1.7"
    monkeypatch.setattr(core, "checked", version_only)
    result = execute(tmp_path, suite, config, "blocked")
    assert result["result_counts"]["blocked"] == 4
    assert result["coverage_status"] == "unavailable"
    run = tmp_path / "outputs/agent2/runs/blocked"
    assert not (run / "build.json").exists()
    assert core.verify_artifacts(run)["status"] == "verified"
    atomic_json(run / "results.json", [])
    assert core.verify_artifacts(run)["status"] == "invalid"


def test_offline_report_escapes_untrusted_text_and_distinguishes_status(tmp_path):
    from agent2.report import render
    atomic_json(tmp_path / "manifest.json", {"run_id": "fixture", "status": "completed", "coverage_status": "gaps_remaining"})
    atomic_json(tmp_path / "results.json", [{"test_id": "TEST-X", "requirement_id": "REQ-X", "status": "error", "reason": "<script>alert(1)</script>"}])
    atomic_json(tmp_path / "traceability.json", {"gaps": [{"status": "gap", "explanation": "<img src=x onerror=alert(1)>"}]})
    summary = render(tmp_path)
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert summary["execution_status"] == "completed"
    assert summary["coverage_status"] == "gaps_remaining"
    assert summary["mcdc"]["observed_decisions"] == 0
    assert "<script>" not in html and "<img " not in html
    assert "&lt;script&gt;" in html and "&lt;img " in html
    assert "not closed coverage" in html


@pytest.mark.parametrize("mutation", ["short_row", "numeric_flag", "wrong_vector_length", "numeric_condition", "unknown_result"])
def test_malformed_mcdc_records_never_claim_coverage(tmp_path, mutation):
    from agent2.mcdc import analyze, reconcile_trace
    row = [1, 1, 1, 10, 0, 0, 0, 0, 5, [True, True],
           [{"conditions": [True, False], "executed": True, "result": True}]]
    if mutation == "short_row": row = [1]
    elif mutation == "numeric_flag": row[9] = [1, True]
    elif mutation == "wrong_vector_length": row[10][0]["conditions"] = [True]
    elif mutation == "numeric_condition": row[10][0]["conditions"] = [1, False]
    else: row[10][0]["result"] = None
    report = {"type": "llvm.coverage.json.export", "version": "3.1.0", "data": [
        {"files": [{"filename": "fixture.cpp", "mcdc_records": [row]}]}]}
    analysis = analyze(report, tmp_path, {}, [], tmp_path)
    assert not analysis["layout_supported"]
    assert analysis["validation_issues"]
    assert not analysis["decisions"]
    assert reconcile_trace({"gaps": []}, analysis)["gaps"][0]["status"] == "unsupported"


@pytest.mark.skipif(not os.environ.get("LLVM_BIN"), reason="Set LLVM_BIN for real compiler integration")
def test_error_profiles_are_retained_but_not_merged(tmp_path):
    from agent2.core import digest, verify_artifacts
    suite, config = prepare(tmp_path)
    source = tmp_path / "harness.cpp"
    source.write_text((tmp_path / "boolean.cpp").read_text().replace(
        "return 0;", "if (std::atoi(argv[4])) return 7;\n    return 0;"), encoding="utf-8")
    cfg = load_json(config)
    cfg["sources"] = ["harness.cpp"]
    cfg["source_hashes"] = {"harness.cpp": digest(source)}
    cfg["decision_mappings"] = []
    atomic_json(config, cfg)
    result = execute(tmp_path, suite, config, "error-profile", Path(os.environ["LLVM_BIN"]))
    assert result["result_counts"] == {"passed": 3, "failed": 0, "blocked": 0, "error": 1}
    run = tmp_path / "outputs/agent2/runs/error-profile"
    assert (run / "tests/TEST-FIXTURE-004/execution.profraw").exists()
    assert (run / "tests/TEST-FIXTURE-004/coverage.json").exists()
    merged = load_json(run / "merge.json")["argv"]
    assert not any("TEST-FIXTURE-004" in str(arg) for arg in merged)
    analysis = load_json(run / "mcdc.json")
    assert any(c["status"] == "gap" for d in analysis["decisions"] for c in d["conditions"])
    assert all(v["test_id"] != "TEST-FIXTURE-004" for d in analysis["decisions"] for v in d["observed_vectors"])
    assert verify_artifacts(run)["status"] == "verified"


@pytest.mark.parametrize("expression", ["(a || b) && c", "(a && a) || b", "!(a && b) || c"])
@pytest.mark.skipif(not os.environ.get("LLVM_BIN"), reason="Set LLVM_BIN for real compiler integration")
def test_real_nested_repeated_and_negated_conditions(tmp_path, expression):
    from itertools import product
    from agent2.core import digest
    suite, config = prepare(tmp_path)
    source = tmp_path / "expression.cpp"
    source.write_text((tmp_path / "boolean.cpp").read_text().replace("(a && b) || c", expression), encoding="utf-8")
    cfg = load_json(config)
    cfg["sources"] = ["expression.cpp"]
    cfg["source_hashes"] = {"expression.cpp": digest(source)}
    cfg["decision_mappings"] = []
    atomic_json(config, cfg)
    template = load_json(suite)["tests"][0]
    tests = []
    for index, (a, b, c) in enumerate(product((False, True), repeat=3)):
        test = copy.deepcopy(template)
        test["test_id"] = f"TEST-EXPRESSION-{index:03}"
        for item, value in zip(test["test_inputs"], (a, b, c)):
            item["value"] = value
        oracle = ((a or b) and c) if expression == "(a || b) && c" else ((a and a) or b) if expression == "(a && a) || b" else (not (a and b) or c)
        test["expected_outputs"][0]["value"] = oracle
        tests.append(test)
    atomic_json(suite, {"schema_version": "1.0.0", "tests": tests})
    result = execute(tmp_path, suite, config, "expressions", Path(os.environ["LLVM_BIN"]))
    assert result["result_counts"]["passed"] == 8
    analysis = load_json(tmp_path / "outputs/agent2/runs/expressions/mcdc.json")
    assert analysis["layout_supported"]
    assert analysis["decisions"]
    for decision in analysis["decisions"]:
        for condition in decision["conditions"]:
            assert condition["status"] == ("covered" if condition["llvm_covered"] and condition["observed_independence_pair"] else "gap" if not condition["llvm_covered"] else "unverified")
            if condition["status"] == "covered":
                pair = condition["independence_evidence"]
                assert pair[0]["result"] != pair[1]["result"]


def test_comparators_and_path_boundaries(tmp_path):
    assert compare(1.0001, 1, {"kind": "approx", "absolute": .001})
    assert not compare(float("nan"), 1, {"kind": "approx"})
    assert not compare(True, 1, {"kind": "exact"})
    assert not compare({"state": True}, {"state": 1}, {"kind": "exact"})
    assert not compare(float("inf"), float("inf"), {"kind": "exact"})
    assert not compare([1], [1, 2], {"kind": "exact"})
    assert compare([1.0, 2.0], [1, 2], {"kind": "approx"})
    with pytest.raises(Agent2Error): local(tmp_path, "../escape")
    with pytest.raises(Agent2Error): identifier("../../escape")


def test_input_gates(tmp_path):
    suite, _ = prepare(tmp_path)
    case = load_json(suite)["tests"][0]
    verify_case(tmp_path, case)
    for key, value in [("review_status", "pending"), ("execution_readiness", "not_assessed"),
                       ("missing_information", ["oracle missing"]), ("requirement_revision", "0" * 16)]:
        changed = copy.deepcopy(case); changed[key] = value
        with pytest.raises((Agent2Error, Agent1Error)): verify_case(tmp_path, changed)
    changed = copy.deepcopy(case)
    changed["expected_outputs"].append(copy.deepcopy(changed["expected_outputs"][0]))
    with pytest.raises(Agent2Error, match="Duplicate names"):
        verify_case(tmp_path, changed)
    (tmp_path / "boolean.cpp").write_text("changed", encoding="utf-8")
    with pytest.raises(Agent1Error): verify_case(tmp_path, case)


def test_latest_review_and_readiness(tmp_path):
    suite, _ = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    run = tmp_path / "outputs/agent1/runs/review"
    path = run / "candidates" / f"{test['test_id']}.json"
    test["review_status"] = "pending"
    atomic_json(path, test)
    review_candidate(tmp_path, "review", test["test_id"], "correct", "approved", "human-fixture", "fixture")
    assert export_run(tmp_path, "review")["human_approved"] == 1
    review_candidate(tmp_path, "review", test["test_id"], "wrong", "rejected", "human-fixture", "corrected review")
    assert export_run(tmp_path, "review")["human_approved"] == 0
    assert len(list((run / "reviews/history").glob("*.json"))) == 1
    test["missing_information"] = ["missing"]
    atomic_json(path, test)
    with pytest.raises(Agent1Error):
        review_candidate(tmp_path, "review", test["test_id"], "correct", "approved", "human-fixture", "bad approval")


def test_unmapped_branches_remain_gaps():
    report = {"data": [{"files": [{"filename": "missing.cpp", "branches": [[1,2,1,8,1,1,0,0,4]]}]}]}
    trace = trace_report([], [], report)
    assert trace["gaps"][0]["status"] == "unverified"
    assert trace["gaps"][0]["linked_requirement"] is None


@pytest.mark.skipif(not os.environ.get("LLVM_BIN"), reason="Set LLVM_BIN for real compiler integration")
def test_real_llvm_execution_and_failed_oracle(tmp_path):
    suite, config = prepare(tmp_path)
    llvm = Path(os.environ["LLVM_BIN"])
    result = execute(tmp_path, suite, config, "truth", llvm)
    assert result["status"] == "completed"
    assert result["result_counts"]["passed"] == 4
    run = tmp_path / "outputs/agent2/runs/truth"
    assert len(list(run.glob("tests/*/execution.profraw"))) == 4
    assert load_json(run / "coverage.json")["data"]
    mcdc = load_json(run / "mcdc.json")
    assert mcdc["layout_supported"]
    assert len(mcdc["decisions"]) == 1
    assert all(c["status"] == "covered" for c in mcdc["decisions"][0]["conditions"])
    assert all(c["observed_independence_pair"] for c in mcdc["decisions"][0]["conditions"])
    trace = load_json(run / "traceability.json")
    decision_span = mcdc["decisions"][0]["span"]
    assert not any(g.get("condition_id", "").startswith("COND-") and g.get("span")
                   and tuple(decision_span[:2]) <= tuple(g["span"][:2]) and tuple(g["span"][2:]) <= tuple(decision_span[2:])
                   for g in trace["gaps"])
    assert (run / "coverage-scoped.json").is_file()
    with pytest.raises(Agent2Error): execute(tmp_path, suite, config, "truth", llvm)
    cases = load_json(suite)
    cases["tests"][0]["expected_outputs"][0]["value"] = False
    atomic_json(suite, cases)
    result = execute(tmp_path, suite, config, "wrong-oracle", llvm)
    assert result["result_counts"]["failed"] == 1
    assert result["status"] == "completed_with_gaps"
    cases["tests"] = cases["tests"][:3]
    atomic_json(suite, cases)
    execute(tmp_path, suite, config, "missing-vector", llvm)
    mcdc = load_json(tmp_path / "outputs/agent2/runs/missing-vector/mcdc.json")
    assert any(c["status"] == "gap" for c in mcdc["decisions"][0]["conditions"])
    native = load_json(config)
    suffix = ".exe" if os.name == "nt" else ""
    native["binary"] = "{run}/native" + suffix
    native["build_commands"] = [["{clang++}", "-std=c++17", "-O0", "-fprofile-instr-generate", "-fcoverage-mapping", "-fcoverage-mcdc",
                                  "{root}/boolean.cpp", "-o", "{run}/native" + suffix]]
    atomic_json(config, native)
    result = execute(tmp_path, suite, config, "native-build", llvm)
    assert result["result_counts"]["failed"] == 1
    assert (tmp_path / "outputs/agent2/runs/native-build/build-0.json").is_file()
    native["binary"] = "{root}/previous.exe"
    atomic_json(config, native)
    with pytest.raises(Agent2Error, match="fresh run directory"):
        execute(tmp_path, suite, config, "stale-native", llvm)


def test_timeout_is_logged(tmp_path):
    import sys
    from agent2.core import command
    path = tmp_path / "timeout.json"
    result = command([sys.executable, "-c", "import time; time.sleep(3)"], tmp_path, path, timeout=.05)
    assert result["error"] == "timeout"
    assert path.exists()


def test_unknown_llvm_layout_is_not_success(tmp_path):
    from agent2.mcdc import analyze
    report = {"type": "llvm.coverage.json.export", "version": "unknown", "data": []}
    assert not analyze(report, tmp_path, {}, [], tmp_path)["layout_supported"]


def test_nonfinite_json_is_rejected(tmp_path):
    from agent1.core import parse_json, atomic_json
    for value in ("NaN", "Infinity", "-Infinity"):
        with pytest.raises(ValueError, match="Non-finite"):
            parse_json('{"result":' + value + '}')
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        parse_json('{"result":true,"result":false}')
    with pytest.raises(ValueError):
        atomic_json(tmp_path / "invalid.json", {"result": float("nan")})
    assert not (tmp_path / "invalid.json").exists()


def test_source_projection_checks_exact_lines(tmp_path):
    from agent2.mcdc import project_span
    original = tmp_path / "original.cpp"
    original.write_text("// original\nbool f() {\nreturn true;\n}\n", encoding="utf-8")
    generated = tmp_path / "slice.inc"
    generated.write_text("bool f() {\nreturn true;\n}\n", encoding="utf-8")
    mapping = {"generated_source": "slice.inc", "generated_first": 1, "generated_last": 3,
               "original_source": "original.cpp", "original_first": 2}
    config = {"source_mappings": [mapping]}
    path, span = project_span(str(generated), [2, 1, 2, 12], config, tmp_path)
    assert path == original
    assert span == [3, 1, 3, 12]
    with pytest.raises(Agent2Error, match="Ambiguous"):
        project_span(str(generated), [2, 1, 2, 12], {"source_mappings": [mapping, mapping]}, tmp_path)
    generated.write_text("bool f() {\nreturn false;\n}\n", encoding="utf-8")
    with pytest.raises(Agent2Error, match="exact excerpt"):
        project_span(str(generated), [2, 1, 2, 12], config, tmp_path)


def test_decision_mapping_requires_current_requirement_revision(tmp_path):
    from agent2.mcdc import analyze
    from agent1.core import content_revision, save_requirement
    suite, config_path = prepare(tmp_path)
    cfg = load_json(config_path)
    raw = [7,12,7,25,0,0,0,0,5,[False,False,False],[]]
    report = {"type": "llvm.coverage.json.export", "version": "3.1.0", "data": [{"files": [{"filename": str(tmp_path / "boolean.cpp"), "mcdc_records": [raw]}]}]}
    assert analyze(report, tmp_path, cfg, [], tmp_path)["decisions"][0]["mapping_status"] == "reviewed"
    stale = load_json(tmp_path / "data/requirements/records/REQ-FIXTURE-001.json")
    stale["required_response"] = "changed response"; stale["revision"] = content_revision(stale); save_requirement(tmp_path, stale)
    assert analyze(report, tmp_path, cfg, [], tmp_path)["decisions"][0]["mapping_status"] == "stale"
    cfg["decision_mappings"][0].pop("requirement_revisions")
    assert analyze(report, tmp_path, cfg, [], tmp_path)["decisions"][0]["mapping_status"] == "unversioned"


@pytest.mark.skipif(not os.environ.get("LLVM_BIN"), reason="Set LLVM_BIN for real compiler integration")
def test_header_scope_excludes_harness(tmp_path):
    suite, config_path = prepare(tmp_path)
    header = tmp_path / "decision.hpp"
    header.write_text("#pragma once\ninline bool decision(bool a, bool b, bool c) { return (a && b) || c; }\n", encoding="utf-8")
    source = tmp_path / "boolean.cpp"
    source.write_text('#include "decision.hpp"\n#include <cstdlib>\n#include <iostream>\nint main(int n, char** a) {\nif (n != 5) return 2;\nstd::cout << "{\\\"result\\\":" << (decision(std::atoi(a[2]), std::atoi(a[3]), std::atoi(a[4])) ? "true" : "false") << "}";\n}\n', encoding="utf-8")
    from agent2.core import digest
    cfg = load_json(config_path)
    cfg["source_hashes"] = {"boolean.cpp": digest(source), "decision.hpp": digest(header)}
    cfg["coverage_sources"] = ["decision.hpp"]
    cfg["decision_mappings"] = []
    atomic_json(config_path, cfg)
    # This is a synthetic compiler-scope test; preserve approved evidence bytes.
    ev_path = next((tmp_path / "data/evidence").glob("*.json"))
    ev = load_json(ev_path)
    original = tmp_path / "evidence-original.cpp"
    original.write_text("documented fixture contract", encoding="utf-8")
    import hashlib
    ev["citation"]["source"] = str(original)
    ev["citation"]["sha256"] = digest(original)
    ev["evidence_id"] = hashlib.sha256(json.dumps([ev["citation"], ev["excerpt"]], sort_keys=True).encode()).hexdigest()
    atomic_json(tmp_path / "data/evidence" / f"{ev['evidence_id']}.json", ev)
    from agent1.core import content_revision, save_requirement
    req = load_json(tmp_path / "data/requirements/records/REQ-FIXTURE-001.json")
    req["evidence_ids"] = [ev["evidence_id"]]; req["revision"] = content_revision(req); save_requirement(tmp_path, req)
    cases = load_json(suite)
    for t in cases["tests"]:
        t["evidence_ids"] = req["evidence_ids"]; t["requirement_revision"] = req["revision"]
    atomic_json(suite, cases)
    result = execute(tmp_path, suite, config_path, "header", Path(os.environ["LLVM_BIN"]))
    assert result["result_counts"]["passed"] == 4
    scoped = load_json(tmp_path / "outputs/agent2/runs/header/coverage-scoped.json")
    assert [Path(f["filename"]).name for g in scoped["data"] for f in g["files"]] == ["decision.hpp"]
    assert all("totals" not in g for g in scoped["data"])

import copy
import os
import shutil
from pathlib import Path

import pytest

from agent1.core import load_json
from agent2.core import Agent2Error, bind_case, compare, digest, verify_artifacts
from agent2.mcdc import project_span
from tools.demo_agent2 import prepare as fixture
from tools.prepare_apmath_catalogue import ROOT, binding_catalogue, prepare
from tools.smoke_apmath_catalogue import engineering_vectors, smoke


def source_workspace(root):
    shutil.copytree(ROOT / "data/ardupilot/libraries/AP_Math", root / "data/ardupilot/libraries/AP_Math")
    shutil.copy2(ROOT / "data/ardupilot/COPYING.txt", root / "data/ardupilot/COPYING.txt")
    (root / "modules/ap_math").mkdir(parents=True)
    for name in ("catalogue_host.hpp", "catalogue_runner.cpp"):
        shutil.copy2(ROOT / "modules/ap_math" / name, root / "modules/ap_math" / name)


def test_catalogue_has_all_draft_interfaces_and_exact_source_projections(tmp_path):
    source_workspace(tmp_path)
    config = prepare(tmp_path)
    assert config["review_status"] == "draft"
    assert set(config["bindings"]) == {f"REQ-APMATH-{i:03}" for i in range(1, 21)}
    assert len({b["entry"] for b in config["bindings"].values()}) == 17
    for mapping in config["source_mappings"]:
        _, span = project_span(str(tmp_path / mapping["generated_source"]),
                              [mapping["generated_first"], 1, mapping["generated_last"], 1], config, tmp_path)
        assert span[0] == mapping["original_first"]
    assert all(digest(tmp_path / name) == sha for name, sha in config["source_hashes"].items())
    contracts = load_json(tmp_path / "outputs/adapters/ap_math-catalogue/abi-contracts.json")
    assert contracts["upstream_revision"] is None
    assert any("not directly observed" in item for item in contracts["review_notes"])
    with pytest.raises(ValueError, match="exists"):
        prepare(tmp_path)


def test_mixed_comparators_do_not_approximate_boolean_flags():
    policy = {"kind": "exact", "fields": {"accel": {"kind": "approx", "absolute": 1e-6}, "return": {"kind": "exact"}}}
    assert compare({"accel": [1.2000001, 1.6], "return": True}, {"accel": [1.2, 1.6], "return": True}, policy)
    assert not compare({"accel": [1.2, 1.6], "return": 1}, {"accel": [1.2, 1.6], "return": True}, policy)
    assert not compare({"accel": [1.2, 1.6]}, {"accel": [1.2, 1.6]}, policy)
    assert not compare(1, 1, policy)
    assert not compare(10**1000, 1, {"kind": "approx"})


def test_per_element_comparison_keeps_mixed_units_separate():
    policy = {"kind": "exact", "elements": [{"kind": "approx", "absolute": 1e-10}, {"kind": "approx", "absolute": .001}]}
    assert compare([1e-11, .0005], [0, 0], policy)
    assert not compare([1e-5, .0005], [0, 0], policy)
    assert not compare([0], [0], policy)
    assert not compare(0, 0, policy)


@pytest.mark.parametrize("dtype,value", [("float32", 1e100), ("float64", 10**1000), ("int32", 2**31), ("int32", True), ("boolean", 1)])
def test_typed_binding_rejects_overflow_and_boolean_number_confusion(tmp_path, dtype, value):
    suite, config = fixture(tmp_path)
    test, module = load_json(suite)["tests"][0], load_json(config)
    binding = module["bindings"][test["requirement_id"]]
    binding["input_contracts"] = {name: {"kind": "boolean" if name == "A" and dtype == "boolean" else "scalar",
                                        "numeric_type": dtype if name == "A" else "float32"} for name in binding["inputs"]}
    test["test_inputs"][0]["value"] = value
    with pytest.raises(Agent2Error, match="incompatible"):
        bind_case(test, module)


def test_typed_binding_checks_dimensions_and_boolean_contract(tmp_path):
    suite, config = fixture(tmp_path)
    test, module = load_json(suite)["tests"][0], load_json(config)
    binding = module["bindings"][test["requirement_id"]]
    binding["input_contracts"] = {name: {"kind": "scalar", "numeric_type": "float32"} for name in binding["inputs"]}
    binding["input_contracts"]["A"] = {"kind": "vector", "numeric_type": "float32", "length": 2}
    with pytest.raises(Agent2Error, match="dimension"):
        bind_case(test, module)
    test["test_inputs"][0]["value"] = [1, 2]
    assert bind_case(test, module)[1] == ["1", "2", "1", "0"]
    binding["input_contracts"]["B"] = {"kind": "scalar", "numeric_type": "boolean"}
    with pytest.raises(Agent2Error, match="inconsistent"):
        bind_case(test, module)


def test_handoff_diagnoses_extreme_numbers_without_aborting(tmp_path):
    from agent1.core import atomic_json
    from tools.check_agent2_handoff import inspect_handoff
    suite, config = fixture(tmp_path)
    test = load_json(suite)["tests"][0]
    test["test_inputs"][0]["value"] = 10**1000
    run = tmp_path / "outputs/agent1/runs/extreme"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    report = inspect_handoff(tmp_path, "extreme", config)
    assert report["blocked"] == 1
    assert {"abi", "input"} <= {i["code"] for i in report["cases"][0]["issues"]}


def test_engineering_vectors_cover_entries_not_all_requirement_claims():
    bindings = binding_catalogue()
    vectors = engineering_vectors()
    covered = {bindings[v["requirement_hint"]]["entry"] for v in vectors}
    assert covered == {b["entry"] for b in bindings.values()}
    assert "REQ-APMATH-012" not in {v["requirement_hint"] for v in vectors}
    assert all(v["oracle_basis"] for v in vectors)


@pytest.mark.parametrize("req,expression", [("REQ-APMATH-008", "abs(accel_after - accel_before)"), ("REQ-APMATH-009", "norm(accel_after - accel_before)")])
def test_jerk_review_proposals_preserve_blockers_and_do_not_eval(tmp_path, req, expression):
    from tools.check_agent2_handoff import jerk_review_proposal
    suite, _ = fixture(tmp_path)
    test = load_json(suite)["tests"][0]
    test["requirement_id"] = req
    test["test_inputs"] = [{"name": "jerk_max", "value": 2, "justification": "fixture"}, {"name": "dt", "value": .5, "justification": "fixture"}]
    test["missing_information"] = ["Source authority unresolved"]
    test["expected_outputs"] = [{"name": "accel_after", "value": {"predicate": expression + " <= 1"}, "basis": "Authored bound"}]
    original = copy.deepcopy(test)
    proposal = jerk_review_proposal(test, binding_catalogue()[req])
    assert test == original
    assert proposal["review_status"] == "pending"
    assert proposal["execution_readiness"] == "blocked_missing_information"
    assert "Source authority unresolved" in proposal["missing_information"]
    assert proposal["expected_outputs"][0]["name"] == "accel_delta_norm"
    assert proposal["expected_outputs"][0]["value"] == 1
    assert proposal["generation_metadata"] == test["generation_metadata"]
    test["expected_outputs"][0]["value"] = {"predicate": "__import__('os').system('DO_NOT_EXECUTE')"}
    assert jerk_review_proposal(test, binding_catalogue()[req]) is None


def test_interface_comparison_does_not_claim_review_completion():
    from tools.audit_project import compare_handoffs
    before = {"candidate_count": 1, "blocked": 1, "preflight_passed": 0, "cases": [{"test_id": "TEST-X", "issues": [{"code": "binding"}, {"code": "execution_gate"}]}]}
    after = copy.deepcopy(before)
    after["cases"][0]["issues"] = [{"code": "execution_gate"}]
    result = compare_handoffs(before, after)
    assert result["same_candidate_ids"]
    assert result["missing_binding_reduction"] == 1
    assert result["after"]["blocked"] == 1


@pytest.mark.skipif(not os.environ.get("LLVM_BIN"), reason="Set LLVM_BIN for real compiler integration")
def test_real_all_entry_catalogue_smoke_retains_profiles_and_draft_status(tmp_path):
    source_workspace(tmp_path)
    prepare(tmp_path)
    config = tmp_path / "outputs/adapters/ap_math-catalogue/module.draft.json"
    before = digest(config)
    result = smoke(tmp_path, config, Path(os.environ["LLVM_BIN"]), "catalogue")
    assert result["status"] == "completed"
    assert result["passed"] == result["total"] == len(engineering_vectors())
    assert result["distinct_entries"] == 17
    assert result["operational_test_approval"] is False
    assert result["config_review_status"] == "draft"
    assert digest(config) == before
    run = tmp_path / "outputs/smoke/catalogue"
    assert len(list(run.glob("tests/*/execution.profraw"))) == result["total"]
    assert verify_artifacts(run)["status"] == "verified"
    assert load_json(run / "mcdc.json")["layout_supported"]
    assert load_json(run / "traceability.json")["gaps"]
    assert "NOT reviewed project test execution" in (run / "report.html").read_text(encoding="utf-8")
    assert not (tmp_path / "data/requirements").exists()
    with pytest.raises(ValueError, match="new engineering run"):
        smoke(tmp_path, config, Path(os.environ["LLVM_BIN"]), "catalogue")

import copy
import io
import json
from pathlib import Path

import pytest

import agent0
from agent1.core import atomic_json, export_run, load_json, revise_candidate, review_candidate
from agent2.core import digest
from tools.audit_project import impact, snapshot
from tools.benchmark_agent1 import benchmark
from tools.demo_agent2 import prepare
from tools.import_external_coverage import compare_reports, ingest
from tools.onboard_module import onboard
from tools.check_agent2_handoff import inspect_handoff


def test_requirement_table_is_portable_without_local_archive(tmp_path):
    from tools.build_ap_math_drafts import requirement_table
    local = tmp_path / "project"
    checked_in = local / "docs/AP_MATH_REQUIREMENTS.md"
    checked_in.parent.mkdir(parents=True)
    checked_in.write_text("fixture requirement table", encoding="utf-8")
    assert requirement_table(local) == checked_in
    checked_in.unlink()
    archived = tmp_path / "DO178C-Requirement-Based-Testing-markdown-archive/docs/AP_MATH_REQUIREMENTS.md"
    archived.parent.mkdir(parents=True)
    archived.write_text("archived fixture", encoding="utf-8")
    assert requirement_table(local) == archived


def test_handoff_diagnostics_do_not_modify_or_approve(tmp_path):
    suite, config = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    test["review_status"] = "pending"
    test["execution_readiness"] = "blocked_missing_information"
    test["missing_information"] = ["Human must approve the input domain"]
    run = tmp_path / "outputs/agent1/runs/diagnostics"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    atomic_json(run / "exports/agent2-tests.json", {"schema_version": "1.0.0", "tests": []})
    before = {str(p.relative_to(tmp_path)): digest(p) for p in tmp_path.rglob("*") if p.is_file()}
    report = inspect_handoff(tmp_path, "diagnostics", config)
    after = {str(p.relative_to(tmp_path)): digest(p) for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after
    assert report["candidate_count"] == report["blocked"] == 1
    assert report["preflight_passed"] == report["exported_test_count"] == 0
    assert report["export_issues"][0]["code"] == "export_schema"
    assert {i["code"] for i in report["cases"][0]["issues"]} == {"execution_gate", "missing_information"}


def test_handoff_reports_independent_blockers_even_when_pending(tmp_path):
    suite, config = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    test["review_status"] = "pending"
    test["requirement_revision"] = "0" * 16
    run = tmp_path / "outputs/agent1/runs/diagnostics"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    module = load_json(config)
    module["review_status"] = "draft"
    module["bindings"] = {}
    atomic_json(config, module)
    (tmp_path / "boolean.cpp").write_text("changed", encoding="utf-8")
    report = inspect_handoff(tmp_path, "diagnostics", config)
    assert {i["code"] for i in report["module_issues"]} == {"module_review", "source_integrity"}
    codes = {i["code"] for i in report["cases"][0]["issues"]}
    assert {"execution_gate", "requirement", "evidence", "binding"} <= codes


def test_handoff_preflight_is_not_execution(tmp_path):
    suite, config = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    run = tmp_path / "outputs/agent1/runs/diagnostics"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    report = inspect_handoff(tmp_path, "diagnostics", config)
    assert report["preflight_passed"] == 1
    assert report["exported_test_count"] is None
    assert not (tmp_path / "outputs/agent2").exists()
    test["test_inputs"][0]["value"] = "unknown"
    test["expected_outputs"][0]["value"] = None
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    report = inspect_handoff(tmp_path, "diagnostics", config)
    assert {"input", "oracle"} <= {i["code"] for i in report["cases"][0]["issues"]}


def test_handoff_uses_current_human_review_and_packets_are_immutable(tmp_path):
    from tools.check_agent2_handoff import review_packet
    suite, config = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    test["review_status"] = "pending"
    run = tmp_path / "outputs/agent1/runs/diagnostics"
    candidate = run / "candidates" / f"{test['test_id']}.json"
    atomic_json(candidate, test)
    review_candidate(tmp_path, "diagnostics", test["test_id"], "correct", "approved", "fixture-human", "fixture only")
    assert inspect_handoff(tmp_path, "diagnostics", config)["preflight_passed"] == 1
    before = digest(candidate)
    result = review_packet(tmp_path, "diagnostics", config, "outputs/audit/packet")
    assert result["status"] == "awaiting_human_review"
    assert digest(candidate) == before
    packet = tmp_path / "outputs/audit/packet"
    inventory = load_json(packet / "inventory.json")["files"]
    assert all(digest(packet / name) == sha for name, sha in inventory.items())
    with pytest.raises(ValueError, match="exists"):
        review_packet(tmp_path, "diagnostics", config, "outputs/audit/packet")
    review_candidate(tmp_path, "diagnostics", test["test_id"], "wrong", "rejected", "fixture-human", "withdrawn")
    assert inspect_handoff(tmp_path, "diagnostics", config)["blocked"] == 1


def test_blank_human_review_identity_is_rejected(tmp_path):
    from agent1.core import review_requirement
    suite, _ = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    run = tmp_path / "outputs/agent1/runs/diagnostics"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    with pytest.raises(ValueError, match="reviewer"):
        review_candidate(tmp_path, "diagnostics", test["test_id"], "correct", "approved", " ", "reason")
    with pytest.raises(ValueError, match="rationale"):
        review_requirement(tmp_path, test["requirement_id"], "approved", "fixture-human", " ")


def test_artifact_bundle_preserves_inventory_object_files(tmp_path):
    import zipfile
    from tools.package_project import package
    obj = tmp_path / "outputs/agent2/runs/example/build/object.o"
    obj.parent.mkdir(parents=True)
    obj.write_bytes(b"synthetic object artifact")
    output = tmp_path / "dist/bundle.zip"
    package(tmp_path, output, include_artifacts=True)
    with zipfile.ZipFile(output) as archive:
        assert "outputs/agent2/runs/example/build/object.o" in archive.namelist()


def test_native_checkout_gate_reports_missing_dependencies_without_mutation(tmp_path):
    from tools.check_native_apmath import inspect_native
    source = tmp_path / "data/ardupilot/libraries/AP_Math/example.h"
    source.parent.mkdir(parents=True)
    source.write_text("// approved local source bytes", encoding="utf-8")
    result = inspect_native(tmp_path, "data/ardupilot-full")
    assert result["status"] == "blocked"
    assert {"commit_pin", "missing_dependency", "source_mismatch"} <= {i["code"] for i in result["issues"]}
    assert not (tmp_path / "data/ardupilot-full").exists()
    with pytest.raises(ValueError):
        inspect_native(tmp_path, "../outside", "a" * 40)


def test_native_checkout_gate_requires_matching_commit_and_source(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from tools.check_native_apmath import inspect_native
    source = tmp_path / "data/ardupilot/libraries/AP_Math/example.h"
    source.parent.mkdir(parents=True)
    source.write_text("// local bytes", encoding="utf-8")
    full = tmp_path / "data/ardupilot-full"
    for name in (".git", "libraries/AP_HAL", "modules/gtest"):
        (full / name).mkdir(parents=True)
    for name in ("waf", "wscript", "libraries/AP_Math/tests/test_segment_intersection.cpp", "libraries/AP_Math/example.h"):
        path = full / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source.read_text() if name.endswith("example.h") else "fixture", encoding="utf-8")
    def git(argv, **kwargs):
        args = argv[3:]
        output = str(full) if args == ["rev-parse", "--show-toplevel"] else "a" * 40 if args == ["rev-parse", "HEAD"] else " " + "b" * 40 + " modules/gtest" if args[0] == "submodule" else ""
        return SimpleNamespace(returncode=0, stdout=output + "\n", stderr="")
    monkeypatch.setattr("tools.check_native_apmath.subprocess.run", git)
    assert inspect_native(tmp_path, "data/ardupilot-full", "a" * 40)["status"] == "preflight_passed"
    mismatch = inspect_native(tmp_path, "data/ardupilot-full", "c" * 40)
    assert any(i["code"] == "commit_mismatch" for i in mismatch["issues"])
    (full / "libraries/AP_Math/example.h").write_text("different source", encoding="utf-8")
    mismatch = inspect_native(tmp_path, "data/ardupilot-full", "a" * 40)
    assert any(i["code"] == "source_mismatch" for i in mismatch["issues"])


def test_snapshot_revision_is_unknown_without_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(agent0, "ROOT", tmp_path)
    source = tmp_path / "data/ardupilot/libraries/AP_Math/a.cpp"
    assert agent0.ardupilot_revisions([source]) == {}


def test_edits_reset_review_and_preserve_original(tmp_path):
    suite, _ = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    run = tmp_path / "outputs/agent1/runs/edits"
    atomic_json(run / "candidates" / f"{test['test_id']}.json", test)
    review_candidate(tmp_path, "edits", test["test_id"], "correct", "approved", "fixture-human", "fixture")
    assert export_run(tmp_path, "edits")["human_approved"] == 1
    test["expected_outputs"][0]["value"] = False
    changed = revise_candidate(tmp_path, "edits", test, "fixture-editor", "Correct the oracle")
    assert changed["review_status"] == "pending"
    assert export_run(tmp_path, "edits")["human_approved"] == 0
    assert len(list((run / "candidate_history" / test["test_id"]).glob("*.json"))) == 1
    review_candidate(tmp_path, "edits", test["test_id"], "correct", "approved", "fixture-human", "Re-review fixture")
    unchanged = load_json(run / "candidates" / f"{test['test_id']}.json")
    revise_candidate(tmp_path, "edits", unchanged, "fixture-editor", "Roundtrip requires fresh review")
    assert export_run(tmp_path, "edits")["human_approved"] == 0


def test_changed_evidence_traces_to_requirements(tmp_path):
    suite, _ = prepare(tmp_path)
    before = snapshot(tmp_path)
    ev = next((tmp_path / "data/evidence").glob("*.json"))
    # Removing evidence also counts as a dependency change.
    after = copy.deepcopy(before)
    after["files"].pop(ev.relative_to(tmp_path).as_posix())
    report = impact(tmp_path, before, after)
    assert report["affected_requirements"] == ["REQ-FIXTURE-001"]
    (tmp_path / "boolean.cpp").write_text("Changed source", encoding="utf-8")
    report = impact(tmp_path, before, snapshot(tmp_path))
    assert "boolean.cpp" in report["changed_files"]
    assert report["affected_requirements"] == ["REQ-FIXTURE-001"]


def test_module_onboarding_does_not_approve(tmp_path):
    (tmp_path / "runner.cpp").write_text("int main() {}", encoding="utf-8")
    config = onboard(tmp_path, "fixture", ["runner.cpp"], tmp_path / "config.json")
    assert config["review_status"] == "draft"
    assert config["bindings"] == {}
    with pytest.raises(ValueError): onboard(tmp_path, "fixture", ["runner.cpp"], tmp_path / "config.json")


def test_external_report_identity_and_comparison(tmp_path):
    raw = tmp_path / "vendor.txt"; raw.write_text("fixture raw report", encoding="utf-8")
    normalized = {"tool": "mock-external-report", "version": "fixture", "mcdc_variant": "masking",
                  "source_sha256": "a"*64, "suite_sha256": "b"*64, "raw_report_sha256": digest(raw),
                  "reviewer": "test-fixture", "rationale": "Import test", "conditions": [
                      {"span": [1,1,1,5], "condition_index": 1, "status": "covered", "evidence_reference": "line 1"}]}
    one = tmp_path / "one.json"; atomic_json(one, normalized)
    ingest(raw, one, tmp_path / "imported")
    normalized["conditions"][0]["status"] = "gap"
    two = tmp_path / "two.json"; atomic_json(two, normalized)
    assert len(compare_reports(one, two)["differences"]) == 1
    normalized["suite_sha256"] = "c"*64; atomic_json(two, normalized)
    with pytest.raises(ValueError): compare_reports(one, two)
    raw.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError): ingest(raw, one, tmp_path / "invalid-import")


def test_batch_preserves_real_request_failures(tmp_path, monkeypatch):
    suite, _ = prepare(tmp_path)
    class Inventory:
        def open(self, *args, **kwargs):
            return io.BytesIO(json.dumps({"models": [{"name": "fixture:model", "digest": "fixture-digest"}]}).encode())
    monkeypatch.setattr("tools.benchmark_agent1.build_opener", lambda *a: Inventory())
    def fail(*args, **kwargs): raise ValueError("synthetic inference failure")
    monkeypatch.setattr("tools.benchmark_agent1.OllamaClient.generate", fail)
    result = benchmark(tmp_path, "failed", "fixture:model", "http://127.0.0.1:11435")
    assert result["attempts"][0]["status"] == "failed"
    run = tmp_path / "outputs/agent1/runs/failed"
    assert list((run / "raw_responses").glob("*.failure.json"))
    assert load_json(run / "manifest.json")["model"]["digest"] == "fixture-digest"
    with pytest.raises(ValueError): benchmark(tmp_path, "failed", "fixture:model", "http://127.0.0.1:11435")


def test_offline_source_mapping_preserves_evidence_identity(tmp_path):
    import hashlib
    from agent1.core import resolve_evidence_source
    from tools.map_sources import map_sources
    source = tmp_path / "data/source.txt"; source.parent.mkdir(); source.write_text("same bytes", encoding="utf-8")
    citation = {"source": "Z:/old-machine/project/data/source.txt", "sha256": digest(source), "revision": None, "kind": "line", "first": 1, "last": 1}
    excerpt = "same bytes"
    eid = hashlib.sha256(json.dumps([citation, excerpt], sort_keys=True).encode()).hexdigest()
    ev = {"evidence_id": eid, "citation": citation, "excerpt": excerpt, "score": 0, "source_category": "interface_documentation"}
    path = tmp_path / "data/evidence" / f"{eid}.json"; atomic_json(path, ev)
    assert map_sources(tmp_path)["mapped"] == 1
    assert resolve_evidence_source(tmp_path, ev) == source
    assert load_json(path)["evidence_id"] == eid
    from agent1.core import content_revision, save_requirement
    _, _ = prepare(tmp_path)
    req = load_json(tmp_path / "data/requirements/records/REQ-FIXTURE-001.json")
    req["evidence_ids"] = [eid]
    req["revision"] = content_revision(req)
    save_requirement(tmp_path, req)
    before = snapshot(tmp_path)
    source.write_text("different", encoding="utf-8")
    with pytest.raises(ValueError): resolve_evidence_source(tmp_path, ev)
    changed = impact(tmp_path, before, snapshot(tmp_path))
    assert "REQ-FIXTURE-001" in changed["affected_requirements"]


def test_portable_bundle_keeps_data_paths_and_excludes_toolchains(tmp_path):
    import zipfile
    from tools.package_project import package
    for relative in ("agent2.py", "agent2/core.py", "tools/demo_agent2.py", "data/evidence/example.json", "data/toolchains/large.zip"):
        path = tmp_path / relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_text("fixture", encoding="utf-8")
    output = tmp_path / "dist/bundle.zip"
    manifest = package(tmp_path, output)
    with zipfile.ZipFile(output) as archive:
        assert "data/evidence/example.json" in archive.namelist()
        assert "agent2/core.py" in archive.namelist()
        assert not any("toolchains" in p for p in archive.namelist())
    assert manifest["sha256"] == digest(output)


def test_unresolved_requirement_information_cannot_disappear(tmp_path):
    from agent1.core import content_revision, generate_candidate, save_requirement
    suite, _ = prepare(tmp_path)
    test = load_json(suite)["tests"][0]
    req_path = tmp_path / "data/requirements/records/REQ-FIXTURE-001.json"
    req = load_json(req_path)
    req["unresolved_information"] = ["Source authority needs confirmation"]
    req["revision"] = content_revision(req); save_requirement(tmp_path, req)
    test["requirement_revision"] = req["revision"]
    evidence = [load_json(p) for p in (tmp_path / "data/evidence").glob("*.json")]
    class Fake:
        def generate(self, *args): return json.dumps(test), {"mock": True}
    candidate = generate_candidate(tmp_path, req, evidence, Fake(), "mock", "inherited")
    assert candidate["execution_readiness"] == "blocked_missing_information"
    assert req["unresolved_information"][0] in candidate["missing_information"]


def test_requirement_wording_edit_updates_structured_ears_fields(tmp_path):
    from agent1.core import review_requirement
    prepare(tmp_path)
    req = review_requirement(tmp_path, "REQ-FIXTURE-001", "approved", "fixture-human", "Edited fixture",
                             "If A is false, the fixture shall return false.")
    assert req["ears_pattern"] == "unwanted_behavior"
    assert req["required_response"] == "return false."
    assert req["trigger_or_state"] == "A is false"


def test_empty_inference_retains_budget_metadata(tmp_path):
    from agent1.core import generate_candidate
    prepare(tmp_path)
    req = load_json(tmp_path / "data/requirements/records/REQ-FIXTURE-001.json")
    evidence = [load_json(p) for p in (tmp_path / "data/evidence").glob("*.json")]
    class Empty:
        def generate(self, *args): return "", {"done_reason": "length", "eval_count": 100}
    with pytest.raises(ValueError, match="Empty model response"):
        generate_candidate(tmp_path, req, evidence, Empty(), "mock-empty", "empty")
    files = list((tmp_path / "outputs/agent1/runs/empty/raw_responses").glob("*.json"))
    assert len(files) == 2
    assert any(load_json(p).get("metadata", {}).get("done_reason") == "length" for p in files)


def test_cpp_slice_scanner_ignores_comment_and_string_braces(tmp_path):
    from tools.smoke_kinematic import function_slice
    source = tmp_path / "source.cpp"
    source.write_text('int f() {\n// }\nconst char *x = "}"; /* } */\nif (x) { return 1; }\nreturn 0;\n}\nint g() { return 2; }\n', encoding="utf-8")
    result = function_slice(source, "int f()")
    assert "return 0;" in result
    assert "int g()" not in result

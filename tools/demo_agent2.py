"""Isolated synthetic fixture; never changes operational requirements or reviews."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from agent1.core import atomic_json, content_revision, now, save_requirement
from agent2.core import digest, execute, identifier

ROOT = Path(__file__).resolve().parents[1]


def prepare(store):
    source = store / "boolean.cpp"
    store.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "tests/fixtures/boolean.cpp", source)
    citation = {"source": str(source.resolve()), "sha256": digest(source), "revision": "synthetic-fixture-v1",
                "kind": "line", "first": 5, "last": 8}
    excerpt = "Synthetic decision: (A && B) || C."
    eid = hashlib.sha256(json.dumps([citation, excerpt], sort_keys=True).encode()).hexdigest()
    ev = {"evidence_id": eid, "citation": citation, "excerpt": excerpt, "score": 1.0, "source_category": "interface_documentation"}
    atomic_json(store / "data/evidence" / f"{eid}.json", ev)
    req = {"schema_version": "1.0.0", "requirement_id": "REQ-FIXTURE-001", "source_requirement": excerpt,
           "source_references": [{"source": str(source.resolve()), "location": "line 5-8", "revision": "synthetic-fixture-v1"}],
           "proposed_ears_statement": "The fixture shall return (A and B) or C.",
           "approved_ears_statement": "The fixture shall return (A and B) or C.", "ears_pattern": "ubiquitous",
           "trigger_or_state": None, "conditions": [], "required_response": "return (A and B) or C.",
           "evidence_ids": [eid], "assumptions": [], "unresolved_information": [], "review_status": "approved",
           "review_history": [{"decision": "approved", "reviewer": "synthetic-test-fixture", "rationale": "Automated test fixture only; not a project requirement approval", "timestamp": now()}]}
    req["revision"] = content_revision(req)
    save_requirement(store, req)
    tests = []
    for i, (a, b, c, expected) in enumerate([(1, 1, 0, True), (0, 1, 0, False), (1, 0, 0, False), (0, 1, 1, True)], 1):
        tests.append({"schema_version": "1.0.0", "test_id": f"TEST-FIXTURE-{i:03}", "requirement_id": req["requirement_id"],
                      "requirement_revision": req["revision"], "test_objective": "Synthetic truth-table fixture", "preconditions": [],
                      "initial_state": None, "test_inputs": [{"name": k, "value": v, "justification": "Hand-checked truth vector"} for k, v in zip("ABC", (a, b, c))],
                      "execution_steps": ["Evaluate fixture once"], "expected_outputs": [{"name": "result", "value": expected, "basis": excerpt}],
                      "expected_state_transitions": [], "test_category": "normal_range", "evidence_ids": [eid], "assumptions": [],
                      "missing_information": [], "rationale": "Synthetic plumbing test only", "review_status": "approved", "execution_readiness": "ready",
                      "generation_metadata": {"attempt_id": f"fixture-{i}", "run_id": "fixture", "model": "none-synthetic-fixture", "prompt_template_version": "1.0.0", "latency_seconds": 0}})
    atomic_json(store / "suite.json", {"schema_version": "1.0.0", "tests": tests})
    atomic_json(store / "module.json", {"module": "synthetic-boolean", "review_status": "approved", "sources": ["boolean.cpp"], "source_hashes": {"boolean.cpp": digest(source)},
                "reviewer": "synthetic-test-fixture", "review_rationale": "Known truth table; not operational approval",
                "decision_mappings": [{"source": "boolean.cpp", "span": [7, 12, 7, 25], "requirement_ids": [req["requirement_id"]],
                                       "requirement_revisions": {req["requirement_id"]: req["revision"]}}],
                "bindings": {req["requirement_id"]: {"entry": "decision", "inputs": list("ABC"), "comparators": {"result": {"kind": "exact"}}}}})
    return store / "suite.json", store / "module.json"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--llvm-bin", type=Path)
    p.add_argument("--run-id", required=True)
    a = p.parse_args()
    store = ROOT / "outputs/fixtures" / identifier(a.run_id)
    if store.exists():
        p.error("Fixture exists; use a new run ID")
    suite, config = prepare(store)
    result = execute(store, suite, config, a.run_id, a.llvm_bin)
    atomic_json(store / "fixture-meaning.json", {"scope": "synthetic only", "truth_vectors": [[1,1,0],[0,1,0],[1,0,0],[0,1,1]],
                "hand_checked_pairs": {"A": ["TEST-FIXTURE-001", "TEST-FIXTURE-002"], "B": ["TEST-FIXTURE-001", "TEST-FIXTURE-003"], "C": ["TEST-FIXTURE-002", "TEST-FIXTURE-004"]},
                "note": "Supplied Boolean values are distinct from short-circuited evaluations. LLVM output must be reconciled with these hand pairs."})
    print(json.dumps(result, indent=2))
    if result["status"] != "completed":
        p.exit(1)


if __name__ == "__main__":
    main()

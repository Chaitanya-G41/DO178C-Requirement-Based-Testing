"""Reproducible, documentation-based candidate specifications; no target execution.

Approval is deliberately external to this script. Uses the existing Agent 1
generation/persistence path with explicitly identified authored JSON, not Ollama.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from agent1.core import (Agent1Error, atomic_json, export_run, generate_candidate,
                         load_json, validate_schema)

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = "Upstream source revision/authority remains unverified; local header SHA-256 is recorded."


class AuthoredCandidate:
    def __init__(self, record):
        self.record = record

    def generate(self, model, prompt, schema):
        return json.dumps(self.record), {"method": "documentation-grounded authored specification", "ollama_used": False}


def scenarios(number):
    # Values below are selected stimuli, never asserted specification limits.
    if number == 1:
        for suffix, category, origin, destination, distance in [
            ("NORMAL", "normal_range", [0, 0], [3, 4], 5),
            ("ZERO", "boundary", [2, -3], [2, -3], 0),
            ("NEGATIVE", "normal_range", [-3, -4], [0, 0], 5),
        ]:
            yield suffix, category, {"origin": origin, "destination": destination}, distance, "Euclidean straight-line horizontal distance; matching arbitrary length units.", ["Approve float specialization, finite input domain and numerical comparison tolerance."]
        return
    if number in (8, 9):
        vector = number == 9
        for suffix, category, current, desired in [("NORMAL", "normal_range", 0, 4), ("ZERO_CHANGE", "boundary", 0, 0)]:
            inputs = {"accel": [current, 0] if vector else current,
                      "accel_desired": [desired, 0] if vector else desired, "jerk_max": 2, "dt": 0.5}
            yield suffix, category, inputs, {"predicate": "norm(accel_after - accel_before) <= 1" if vector else "abs(accel_after - accel_before) <= 1"}, "Documented jerk bound: jerk_max * dt = 1. This checks the bound only, not a unique update law.", ["Approve consistent units, finite positive parameter domain and tolerance; 'toward' does not specify exact progress or overshoot policy."]
        return
    if number == 14:
        yield "EXCEEDS", "robustness", {"vel_norm": [0, 0], "accel": [3, 4], "accel_max": 2}, {"accel": [1.2, 1.6], "return": True}, "Header specifies direction-preserving magnitude limiting for zero vel_norm; scaling (3,4) to magnitude 2 yields (1.2,1.6).", ["Approve finite input domain and numerical tolerance; requirement says 'to' while general header guarantees 'within'. This case uses the documented simple magnitude limiter."]
        yield "AT_LIMIT", "boundary", {"vel_norm": [0, 0], "accel": [0, 2], "accel_max": 2}, None, "The requirement trigger is false at equality.", ["Approve unchanged output and false return at equality; this response is not explicitly required by REQ-APMATH-014."]
        return
    if number == 18:
        yield "ZERO", "robustness", {"direction": [0, 0, 0], "max_xy": 2, "max_z_neg": 3, "max_z_pos": 4}, 0, "REQ-APMATH-018 and control.h:208 explicitly require return zero for zero direction; other limits are positive.", []
        yield "ZERO_BOUNDARY", "boundary", {"direction": [0, 0, 0], "max_xy": 1, "max_z_neg": 1, "max_z_pos": 1}, 0, "Exact zero direction is the specified abnormal boundary; all other limits are positive.", []
        return
    if number == 19:
        for suffix, limits in [
            ("ZERO_XY", (0, 2, 3)),
            ("ZERO_Z_NEG", (2, 0, 3)),
            ("ZERO_Z_POS", (2, 3, 0)),
        ]:
            yield (suffix, "robustness", {"direction": [1, 0, 1], "max_xy": limits[0],
                    "max_z_neg": limits[1], "max_z_pos": limits[2]}, 0,
                   "control.h explicitly states that any zero limit returns zero.",
                   ["Clarify the conflict between the positive-limit precondition and zero-limit response; approve numerical comparison tolerance."])
        return
    gaps = {
        2: "Bearing axis convention, rotation sense, output wrap interval, coincident-point response and tolerance are unspecified.",
        3: "Bearing axis convention, rotation sense, centidegree wrap interval, coincident-point response and tolerance are unspecified.",
        4: "Approve latitude/longitude/height units, axis convention, WGS84 constants and numerical tolerance before numerical oracle construction.",
        5: "Approve ECEF units, output angle units, WGS84 constants, singularity handling and numerical tolerance.",
        6: "Accepted latitude bounds, inclusive endpoints and float versus int32 scaling are absent from the cited requirement/comment.",
        7: "Accepted longitude bounds, inclusive endpoints and float versus int32 scaling are absent from the cited requirement/comment.",
        10: "Clarify whether bounds apply to intermediate acceleration target or returned jerk-shaped acceleration, especially when initial acceleration is outside bounds.",
        11: "Specify total magnitude bound, initial-state restrictions, target versus output limit ordering and tolerance.",
        12: "Total angular velocity is intermediate, not a returned interface value; define an approved observable oracle and both min/max limits.",
        13: "Clarify target versus returned acceleration limiting, zero disables limit, admissible initial state and tolerance.",
        15: "Specify braking allocation rule, valid domain and tolerance; priority wording alone does not uniquely determine vector components.",
        16: "Define linear-region threshold, equality ownership, gain/domain, proportional law and dt constraint before selecting an in-state vector.",
        17: "Define square-root-region threshold, offset and sign in the response law, equality ownership and dt constraint.",
        20: "Define the roll/pitch mapping, angle-limit precedence, coupled limiting behavior and numerical tolerance before asserting a numerical output.",
    }
    configurations = [("UNRESOLVED", "normal_range", {})]
    if number in (6, 7):
        configurations = [("TRIGGER", "normal_range", {"invoke_function": True}), ("NO_TRIGGER", "other", {"invoke_function": False})]
    elif number in (10, 11, 12, 13):
        flag = "limit_total_accel" if number in (10, 11) else "limit_total"
        configurations = [("ENABLED", "normal_range", {flag: True}), ("DISABLED", "other", {flag: False})]
    elif number in (16, 17):
        configurations = [("INSIDE", "normal_range", {"region": "specified region; numeric boundary unresolved"}), ("OUTSIDE", "other", {"region": "outside specified region; numeric boundary unresolved"})]
    for suffix, category, inputs in configurations:
        missing = [gaps[number], "Concrete complete input vector and expected result await clarification."]
        if suffix in ("NO_TRIGGER", "DISABLED", "OUTSIDE"):
            missing.append("No complementary response is specified by this requirement; do not infer its inverse. No-call case has no function return to assert.")
        yield suffix, category, inputs or {"unresolved_input_vector": None}, None, "No numerical oracle is asserted; incomplete candidate retained for evaluation.", missing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    run = ROOT / "outputs/agent1/runs" / args.run_id
    if run.exists():
        raise Agent1Error("Choose a new run ID to preserve prior candidates and reviews")
    requirements = [load_json(ROOT / "data/requirements/records" / f"REQ-APMATH-{i:03d}.json") for i in range(1, 21)]
    if any(r["review_status"] != "approved" for r in requirements):
        raise Agent1Error("All 20 inputs must have recorded human approval")
    outputs = []
    coverage = []
    for number, req in enumerate(requirements, 1):
        evidence = [load_json(ROOT / "data/evidence" / f"{eid}.json") for eid in req["evidence_ids"]]
        atomic_json(run / "inputs" / f"{req['requirement_id']}.json", req)
        for ev in evidence:
            atomic_json(run / "evidence" / f"{ev['evidence_id']}.json", ev)
        cases = []
        for suffix, category, inputs, expected, basis, missing in scenarios(number):
            missing = [PROVENANCE, *missing]
            record = {
                "schema_version": "1.0.0", "test_id": f"TEST-APMATH-{number:03d}-{suffix}",
                "requirement_id": req["requirement_id"], "requirement_revision": req["revision"],
                "test_objective": f"{suffix}: {req['approved_ears_statement']}",
                "preconditions": ["Use the cited AP_Math header snapshot and mapped function interface.", "Resolve missing_information and obtain human test review before execution."],
                "initial_state": {"accel": inputs["accel"]} if "accel" in inputs else None,
                "test_inputs": [{"name": k, "value": v, "units": None, "justification": "Selected scenario stimulus; not a claimed specification limit. Null or descriptive values identify incomplete inputs."} for k, v in inputs.items()],
                "execution_steps": ["Resolve the listed blockers and bind the approved interface in the Agent 2 harness.", "Initialize the listed inputs and referenced output variables.", "Apply the specified trigger/configuration; invoke the mapped function once unless invoke_function is false.", "Compare only the specified expected result using the approved comparison policy; if null, do not execute an assertion."],
                "expected_outputs": [{"name": "accel_after" if number in (8, 9) else "result", "value": expected, "units": None, "basis": basis}],
                "expected_state_transitions": [], "test_category": category,
                "evidence_ids": req["evidence_ids"], "assumptions": [], "missing_information": missing,
                "rationale": basis, "review_status": "pending", "execution_readiness": "blocked_missing_information",
                "generation_metadata": {"attempt_id": "assigned-by-agent1", "run_id": args.run_id,
                    "model": "authored-specification-no-local-inference", "prompt_template_version": "1.0.0", "latency_seconds": 0,
                    "method": "documentation-grounded authored specification", "generator": "tools/generate_ap_math_candidates.py",
                    "expected_result_complete": expected is not None, "execution_performed": False},
            }
            result = generate_candidate(ROOT, req, evidence, AuthoredCandidate(record), "authored-specification-no-local-inference", args.run_id)
            validate_schema(result, "test-case-v1.schema.json")
            outputs.append(result)
            cases.append(result["test_id"])
        coverage.append({"requirement_id": req["requirement_id"], "candidate_ids": cases})
    export_run(ROOT, args.run_id)
    summary = {"run_id": args.run_id, "approved_requirements": 20, "unapproved_requirements": [],
               "candidate_count": len(outputs), "categories": dict(Counter(t["test_category"] for t in outputs)),
               "with_specified_expected_result": sum(t["generation_metadata"]["expected_result_complete"] for t in outputs),
               "all_candidates_pending_human_review": True, "all_candidates_blocked": True,
               "coverage_kind": "candidate requirement mapping only; no execution or structural coverage", "requirements": coverage,
               "unresolved": {t["test_id"]: t["missing_information"] for t in outputs}}
    atomic_json(run / "candidate-suite.json", {"schema_version": "1.0.0", "tests": outputs})
    atomic_json(run / "summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("requirements", "unresolved")}, indent=2))


if __name__ == "__main__":
    main()

"""Read-only Agent 1 -> Agent 2 diagnostics. Never approve, export or build."""
import argparse
import json
import math
from copy import deepcopy
from pathlib import Path

from agent1.core import (content_revision, load_json, now, resolve_evidence_source,
                         validate_evidence, validate_schema)
from agent2.core import bind_case, compare, digest, finite_number, identifier, local, verify_case


def jerk_review_proposal(test, binding):
    """Recognize only the two existing authored predicate forms; never eval prose."""
    operators = {"REQ-APMATH-008": "abs(accel_after - accel_before)",
                 "REQ-APMATH-009": "norm(accel_after - accel_before)"}
    expression = operators.get(test.get("requirement_id"))
    if not expression or "accel_delta_norm" not in binding.get("comparators", {}) or len(test.get("expected_outputs", [])) != 1:
        return None
    values = {item["name"]: item["value"] for item in test["test_inputs"]}
    jerk, dt = values.get("jerk_max"), values.get("dt")
    if not finite_number(jerk) or not finite_number(dt) or jerk <= 0 or dt < 0:
        return None
    bound = jerk * dt
    expected = test["expected_outputs"][0]
    if not finite_number(bound) or expected["name"] != "accel_after" or expected["value"] != {"predicate": f"{expression} <= {bound:g}"}:
        return None
    proposed = deepcopy(test)
    proposed["review_status"] = "pending"
    proposed["execution_readiness"] = "blocked_missing_information"
    proposed["expected_outputs"] = [{"name": "accel_delta_norm", "value": bound,
        "units": expected.get("units"), "basis": "Proposed structured upper bound jerk_max * dt from the existing jerk-bound requirement/predicate; host observes the actual acceleration delta norm"}]
    proposed["missing_information"] = list(dict.fromkeys([*test["missing_information"],
        "Human must review the structured acceleration-delta metric, numerical upper-bound tolerance and host observation before accepting this proposal."]))
    validate_schema(proposed, "test-case-v1.schema.json")
    return proposed


def inspect_handoff(root, run_id, config_path):
    root = root.resolve()
    identifier(run_id)
    run = root / "outputs/agent1/runs" / run_id
    if not run.is_dir():
        raise ValueError("Agent 1 run directory does not exist")
    config = load_json(config_path)
    validate_schema(config, "module-v1.schema.json")
    module_issues = []

    def check(issues, code, operation):
        try:
            operation()
        except (ValueError, OSError, KeyError, TypeError) as error:
            issues.append({"code": code, "reason": str(error)})

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    check(module_issues, "module_review", lambda: require(
        config["review_status"] == "approved" and bool(config["reviewer"].strip())
        and bool(config["review_rationale"].strip()), "Module config requires explicit human review"))
    tracked = config["source_hashes"]
    for name in set(config["sources"] + config.get("coverage_sources", config["sources"])):
        check(module_issues, "source_tracking", lambda name=name: require(
            name in tracked, f"Source lacks a reviewed hash: {name}"))
    for name, expected in sorted(tracked.items()):
        check(module_issues, "source_integrity", lambda name=name, expected=expected: require(
            digest(local(root, name)) == expected, f"Source hash changed: {name}"))
    for mapping in config.get("source_mappings", []):
        def projection(mapping=mapping):
            from agent2.mcdc import project_span
            require(mapping["generated_source"] in tracked and mapping["original_source"] in tracked,
                    "Both projection files need reviewed hashes")
            require(mapping["generated_last"] >= mapping["generated_first"], "Invalid projection range")
            project_span(str(local(root, mapping["generated_source"])),
                         [mapping["generated_first"], 1, mapping["generated_last"], 1], config, root)
        check(module_issues, "source_projection", projection)

    cases = []
    seen = set()
    for path in sorted((run / "candidates").glob("*.json")):
        test = load_json(path)
        issues = []
        check(issues, "test_schema", lambda: validate_schema(test, "test-case-v1.schema.json"))
        if issues:
            cases.append({"path": str(path.relative_to(root)), "status": "blocked", "issues": issues})
            continue
        tid, rid = test["test_id"], test["requirement_id"]
        # Agent 1 keeps the source candidate pending and stores approval separately.
        # Only use that reviewed copy when it still matches the current candidate.
        review_path, approved_path = run / "reviews" / f"{tid}.json", run / "approved" / f"{tid}.json"
        if review_path.is_file():
            review = load_json(review_path)
            if review.get("disposition") == "approved" and review.get("quality") == "correct" and not review.get("invalidated_by_edit") and approved_path.is_file():
                approved = load_json(approved_path)
                current = deepcopy(test)
                current["review_status"] = "approved"
                if approved == current:
                    test = approved
            elif review.get("disposition") in {"rejected", "requires_revision"}:
                test = deepcopy(test)
                test["review_status"] = review["disposition"]
        check(issues, "test_identifier", lambda: identifier(tid))
        check(issues, "duplicate_test_id", lambda: require(tid not in seen, f"Duplicate test ID: {tid}"))
        seen.add(tid)
        # The real execution gate remains authoritative; other checks diagnose independent blockers.
        check(issues, "execution_gate", lambda: verify_case(root, test))
        for text in test["missing_information"]:
            issues.append({"code": "missing_information", "reason": text})
        for text in test["assumptions"]:
            issues.append({"code": "unresolved_assumption", "reason": text})

        def requirement():
            req = load_json(root / "data/requirements/records" / f"{rid}.json")
            validate_schema(req, "requirement-v1.schema.json")
            require(req["review_status"] == "approved" and req["revision"] == content_revision(req)
                    and req["revision"] == test["requirement_revision"], "Requirement is stale or not approved")
            require(set(test["evidence_ids"]) <= set(req["evidence_ids"]), "Test evidence is not linked to requirement")
        check(issues, "requirement", requirement)
        for eid in test["evidence_ids"]:
            def evidence(eid=eid):
                ev = load_json(root / "data/evidence" / f"{eid}.json")
                validate_evidence(ev)
                resolve_evidence_source(root, ev)
            check(issues, "evidence", evidence)

        binding = config["bindings"].get(rid)
        if not binding:
            issues.append({"code": "binding", "reason": f"No harness binding for {rid}"})
        else:
            check(issues, "abi", lambda: bind_case(test, config))
            values = {item["name"]: item["value"] for item in test["test_inputs"]}
            for name in binding["inputs"]:
                def input_value(name=name):
                    value = values[name]
                    flat = value if isinstance(value, list) else [value]
                    require(all(isinstance(v, bool) or finite_number(v) for v in flat),
                            f"Input {name} must contain concrete finite scalars")
                check(issues, "input", input_value)
            for expected in test["expected_outputs"]:
                def oracle(expected=expected):
                    policy = binding["comparators"][expected["name"]]
                    require(expected["value"] is not None and compare(expected["value"], expected["value"], policy),
                            f"Output {expected['name']} is unresolved or incompatible with comparator")
                check(issues, "oracle", oracle)
        cases.append({"path": path.relative_to(root).as_posix(), "test_id": tid, "requirement_id": rid,
                      "review_status": test["review_status"], "execution_readiness": test["execution_readiness"],
                      "status": "blocked" if issues or module_issues else "preflight_passed", "issues": issues})

    export = run / "exports/agent2-tests.json"
    exported = None
    export_issues = []
    if export.is_file():
        suite = load_json(export)
        check(export_issues, "export_schema", lambda: validate_schema(suite, "agent2-suite-v1.schema.json"))
        if isinstance(suite, dict) and isinstance(suite.get("tests"), list):
            exported = len(suite["tests"])
    else:
        export_issues.append({"code": "export_missing", "reason": "No exported suite exists"})
    return {"created": now(), "agent1_run": run_id, "config_sha256": digest(config_path),
            "scope": "Candidate diagnostics only; no approval, export, compilation or execution performed. Exported copies still require executor validation.",
            "module_issues": module_issues, "export_issues": export_issues,
            "candidate_count": len(cases), "exported_test_count": exported,
            "preflight_passed": sum(c["status"] == "preflight_passed" for c in cases),
            "blocked": sum(c["status"] == "blocked" for c in cases), "cases": cases}


def review_packet(root, run_id, config_path, destination):
    """Snapshot review inputs in a new directory; never create approvals."""
    from agent1.core import atomic_json
    root = root.resolve()
    destination = local(root, destination)
    if destination.exists():
        raise ValueError("Review packet exists; choose a fresh directory")
    report = inspect_handoff(root, run_id, config_path)
    destination.mkdir(parents=True)
    run = root / "outputs/agent1/runs" / run_id
    originals = {}
    proposals = []
    module = load_json(config_path)

    def snapshot(path, relative):
        originals[relative] = {"original_sha256": digest(path), "original_path": str(path)}
        atomic_json(destination / relative, load_json(path))

    snapshot(config_path, "module.snapshot.json")
    snapshot_paths = set()
    for case in report["cases"]:
        path = root / case["path"]
        snapshot(path, "candidates/" + path.name)
        test = load_json(path)
        if isinstance(test, dict):
            proposal = jerk_review_proposal(test, module["bindings"].get(test.get("requirement_id"), {}))
            if proposal:
                relative = "proposals/" + path.name
                atomic_json(destination / relative, proposal)
                proposals.append({"test_id": test["test_id"], "path": relative,
                                  "status": "pending", "reason": "Replace recognized authored prose bound with an explicit observed numeric metric; original blockers retained"})
        rid = test.get("requirement_id", "")
        if isinstance(rid, str) and rid.startswith("REQ-") and Path(rid).name == rid:
            req = root / "data/requirements/records" / f"{rid}.json"
            if req.is_file():
                snapshot_paths.add((req, "requirements/" + req.name))
        for eid in test.get("evidence_ids", []):
            if isinstance(eid, str) and len(eid) == 64 and all(c in "0123456789abcdef" for c in eid):
                ev = root / "data/evidence" / f"{eid}.json"
                if ev.is_file():
                    snapshot_paths.add((ev, "evidence/" + ev.name))
    for path, relative in sorted(snapshot_paths):
        snapshot(path, relative)
    atomic_json(destination / "diagnostics.json", report)
    atomic_json(destination / "review-queue.json", {
        "status": "awaiting_human_review", "created": now(), "agent1_run": run_id,
        "scope": "Review input snapshots only; not an executable suite, a revised candidate or an approval",
        "first_milestone": "Review REQ-APMATH-001 distance candidates and bounded adapter before broader bindings",
        "required_decisions": [
            "Establish source authority or explicitly disposition the bounded snapshot's limitation",
            "Review float specialization, finite input domain, matching units and comparison tolerances",
            "Review Vector2 dependency substitute and keep the full-native-build limitation explicit",
            "Resolve candidate blockers through revise-test, then perform independent test review",
            "Review module config and export only current, ready, approved tests"],
        "do_not": "Do not clear blockers or approve by editing packet snapshots; use the recorded Agent 1 review workflow",
        "proposed_revisions": proposals,
        "inputs": originals})
    inventory = {p.relative_to(destination).as_posix(): digest(p) for p in destination.rglob("*") if p.is_file()}
    atomic_json(destination / "inventory.json", {"files": inventory, "note": "Unsigned snapshot consistency inventory"})
    return {"packet": str(destination), "snapshots": len(originals), "proposed_revisions": len(proposals), "candidate_count": report["candidate_count"], "status": "awaiting_human_review"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-packet", help="Create a new in-repository review snapshot directory, without approvals")
    args = parser.parse_args()
    if args.review_packet:
        if args.output:
            parser.error("Choose either --output or --review-packet")
        print(json.dumps(review_packet(args.root, args.run_id, args.config, args.review_packet), indent=2))
        return
    report = inspect_handoff(args.root, args.run_id, args.config)
    payload = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(payload)
        print(json.dumps({k: report[k] for k in ("candidate_count", "exported_test_count", "preflight_passed", "blocked")}, indent=2))
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()

"""Snapshot provenance and compare software changes without invalidating user artifacts."""
import argparse
import json
from collections import Counter
from pathlib import Path

from agent1.core import atomic_json, load_json, now
from agent2.core import digest


def snapshot(root):
    files = {}
    for folder, patterns in [("agent1", ["*.py"]), ("agent2", ["*.py"]), ("schemas", ["*.json"]),
                             ("modules", ["*.json", "*.cpp", "*.hpp", "*.ads", "*.adb", "*.sh", "*.py"]),
                             ("tools", ["*.py", "*.sh"]), ("deployment", ["*.sh", "*.env"]),
                             ("outputs/adapters", ["*.json", "*.cpp", "*.hpp", "*.inc"]), ("data/requirements/records", ["*.json"]),
                             ("data/evidence", ["*.json"]), ("data/ardupilot/libraries/AP_Math", ["*.h", "*.cpp"])]:
        for pattern in patterns:
            for path in (root / folder).rglob(pattern):
                files[path.relative_to(root).as_posix()] = digest(path)
    for path in (root / "agent0.py", root / "agent1.py", root / "agent2.py"):
        if path.exists():
            files[path.relative_to(root).as_posix()] = digest(path)
    # General modules may cite sources outside the initial AP_Math corpus.
    mapping_path = root / "data/source-map.json"
    mapping = load_json(mapping_path) if mapping_path.exists() else {}
    if mapping_path.exists():
        files["data/source-map.json"] = digest(mapping_path)
    unavailable = []
    for path in (root / "data/evidence").glob("*.json"):
        ev = load_json(path)
        original = ev["citation"]["source"]
        source = Path(original)
        if not source.is_file() and original in mapping:
            source = root / mapping[original]
        if source.is_file() and source.resolve().is_relative_to(root.resolve()):
            files[source.resolve().relative_to(root.resolve()).as_posix()] = digest(source)
        else:
            unavailable.append(original)
    return {"created": now(), "files": files, "unavailable_sources": sorted(set(unavailable)),
            "note": "Hash snapshot; review authority and upstream commit are separate evidence."}


def impact(root, before, after):
    changed = sorted(k for k in before["files"].keys() | after["files"].keys() if before["files"].get(k) != after["files"].get(k))
    changed_set = set(changed)
    req_ids = {Path(k).stem for k in changed if k.startswith("data/requirements/records/")}
    evidence = {Path(k).stem for k in changed if k.startswith("data/evidence/")}
    mapping_path = root / "data/source-map.json"
    mapping = load_json(mapping_path) if mapping_path.exists() else {}
    for path in (root / "data/evidence").glob("*.json"):
        ev = load_json(path)
        source = Path(ev["citation"]["source"])
        if not source.is_file() and ev["citation"]["source"] in mapping:
            source = root / mapping[ev["citation"]["source"]]
        relative = source.resolve().relative_to(root.resolve()).as_posix() if source.resolve().is_relative_to(root.resolve()) else None
        if relative in changed_set or f"data/evidence/{path.name}" in changed_set:
            evidence.add(ev["evidence_id"])
    for path in (root / "data/requirements/records").glob("*.json"):
        req = load_json(path)
        if evidence.intersection(req["evidence_ids"]):
            req_ids.add(req["requirement_id"])
    broad = any(k.startswith(("agent1/", "agent2/", "schemas/", "modules/", "tools/", "deployment/", "outputs/adapters/")) or k in ("agent0.py", "agent1.py", "agent2.py", "data/source-map.json") for k in changed)
    tests = []
    for path in (root / "outputs/agent1/runs").glob("*/candidates/*.json"):
        test = load_json(path)
        if broad or test["requirement_id"] in req_ids:
            tests.append({"path": path.relative_to(root).as_posix(), "test_id": test["test_id"], "requirement_id": test["requirement_id"]})
    return {"created": now(), "changed_files": changed, "affected_requirements": sorted(req_ids), "affected_tests": tests,
            "conservative_global_revalidation": broad, "note": "Conservative file/evidence dependency analysis; no automatic semantic equivalence claim."}


def compare_handoffs(before, after):
    def counts(report):
        return dict(Counter(issue["code"] for case in report["cases"] for issue in case["issues"]))
    a, b = counts(before), counts(after)
    first = {case.get("test_id") for case in before["cases"]}
    second = {case.get("test_id") for case in after["cases"]}
    return {"created": now(), "same_candidate_ids": first == second,
            "before": {"candidate_count": before["candidate_count"], "blocked": before["blocked"], "preflight_passed": before["preflight_passed"], "issue_counts": a},
            "after": {"candidate_count": after["candidate_count"], "blocked": after["blocked"], "preflight_passed": after["preflight_passed"], "issue_counts": b},
            "missing_binding_reduction": a.get("binding", 0) - b.get("binding", 0),
            "scope": "Diagnostic interface coverage only. Not formal test/requirement coverage, a cross-module generalization result, model performance or human repair effort."}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--store", type=Path, default=Path.cwd())
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("snapshot"); s.add_argument("output", type=Path)
    s = sub.add_parser("impact"); s.add_argument("before", type=Path); s.add_argument("after", type=Path); s.add_argument("output", type=Path)
    s = sub.add_parser("handoff"); s.add_argument("before", type=Path); s.add_argument("after", type=Path); s.add_argument("output", type=Path)
    a = p.parse_args()
    result = snapshot(a.store.resolve()) if a.command == "snapshot" else compare_handoffs(load_json(a.before), load_json(a.after)) if a.command == "handoff" else impact(a.store.resolve(), load_json(a.before), load_json(a.after))
    if a.output.exists():
        p.error("Output exists; choose a new filename")
    atomic_json(a.output, result)
    print(json.dumps({"saved": str(a.output), "items": len(result.get("files", result.get("changed_files", [])))}, indent=2))


if __name__ == "__main__":
    main()

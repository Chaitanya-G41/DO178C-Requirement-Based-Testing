"""Decode the explicitly supported LLVM JSON layout and retain all raw evidence."""
import hashlib
from itertools import combinations
from pathlib import Path

from agent1.core import load_json, content_revision
from .core import digest, local, Agent2Error


def project_span(source, span, config, store):
    """Map extracted-source coordinates only after exact source-line verification."""
    matches = []
    for mapping in config.get("source_mappings", []):
        generated = local(store, mapping["generated_source"])
        if generated != Path(source).resolve() or not (mapping["generated_first"] <= span[0] <= span[2] <= mapping["generated_last"]):
            continue
        original = local(store, mapping["original_source"])
        count = mapping["generated_last"] - mapping["generated_first"] + 1
        if count <= 0:
            raise Agent2Error("Invalid source mapping range")
        actual = generated.read_text(encoding="utf-8").splitlines()[mapping["generated_first"]-1:mapping["generated_last"]]
        expected = original.read_text(encoding="utf-8").splitlines()[mapping["original_first"]-1:mapping["original_first"]-1+count]
        if len(actual) != count or actual != expected:
            raise Agent2Error("Source projection is not an exact excerpt of the original file")
        delta = mapping["original_first"] - mapping["generated_first"]
        matches.append((original, [span[0]+delta, span[1], span[2]+delta, span[3]]))
    if len(matches) > 1:
        raise Agent2Error("Ambiguous overlapping source projections")
    return matches[0] if matches else (Path(source).resolve(), span)


def decode(report):
    """Fail closed on malformed condition records instead of silently dropping them."""
    if not isinstance(report, dict) or report.get("type") != "llvm.coverage.json.export" or report.get("version") != "3.1.0":
        return [], ["Unrecognized LLVM export type/version"]
    rows, errors = [], []
    try:
        for group in report["data"]:
            for source in group["files"]:
                for row in source.get("mcdc_records", []):
                    valid = (isinstance(row, list) and len(row) == 11
                             and all(type(n) is int and n > 0 for n in row[:4])
                             and tuple(row[:2]) <= tuple(row[2:4])
                             and isinstance(row[9], list) and bool(row[9])
                             and all(type(flag) is bool for flag in row[9])
                             and isinstance(row[10], list))
                    if valid:
                        for vector in row[10]:
                            valid = (isinstance(vector, dict) and set(vector) == {"conditions", "executed", "result"} and type(vector.get("executed")) is bool
                                     and type(vector.get("result")) is bool
                                     and isinstance(vector.get("conditions"), list)
                                     and len(vector["conditions"]) == len(row[9])
                                     and all(value is None or type(value) is bool for value in vector["conditions"]))
                            if not valid:
                                break
                    if not valid or not isinstance(source.get("filename"), str):
                        errors.append(f"Malformed MC/DC record in {source.get('filename', '<unknown>')}")
                    else:
                        rows.append((source["filename"], row))
    except (KeyError, TypeError, AttributeError):
        errors.append("Malformed LLVM data/files structure")
    return ([] if errors else rows), errors


def records(report):
    return decode(report)[0]


def analyze(report, run, config, tests, store):
    per_test = {}
    merged_rows, validation_issues = decode(report)
    results_path = run / "results.json"
    usable = {r["test_id"] for r in load_json(results_path) if r["status"] in {"passed", "failed"}} if results_path.exists() else set()
    for test in tests:
        path = run / "tests" / test["test_id"] / "coverage.json"
        if path.exists() and test["test_id"] in usable:
            rows, issues = decode(load_json(path))
            per_test[test["test_id"]] = rows
            validation_issues.extend(f"{test['test_id']}: {issue}" for issue in issues)
    output = []
    for source, record in merged_rows:
        span = record[:4]
        sha = digest(source) if Path(source).is_file() else "unavailable"
        path, original_span = project_span(source, span, config, store)
        original_sha = digest(path) if path.is_file() else "unavailable"
        source_key = path.relative_to(store.resolve()).as_posix() if path.is_relative_to(store.resolve()) else path.as_posix()
        did = "DEC-" + hashlib.sha256(f"{source_key}:{original_sha}:{original_span}".encode()).hexdigest()[:16]
        mapping = next((m for m in config.get("decision_mappings", [])
                        if ((store / m["source"]).resolve(), m["span"]) in
                        [(Path(source).resolve(), span), (path, original_span)]), None)
        mapping_status = "unmapped"
        if mapping:
            pinned = mapping.get("requirement_revisions", {})
            mapping_status = "reviewed" if mapping["requirement_ids"] and all(rid in pinned for rid in mapping["requirement_ids"]) else "unversioned"
            if mapping_status == "reviewed":
                for rid in mapping["requirement_ids"]:
                    record_path = store / "data/requirements/records" / f"{rid}.json"
                    req = load_json(record_path) if record_path.is_file() else {}
                    if req.get("revision") != pinned[rid] or req.get("review_status") != "approved" or req.get("revision") != content_revision(req):
                        mapping_status = "stale"
        observed = []
        for tid, rows in per_test.items():
            for filename, row in rows:
                if filename == source and row[:4] == span:
                    observed.extend({"test_id": tid, "vector_index": index, **v} for index, v in enumerate(row[10]) if v.get("executed"))
        conditions = []
        for index, covered in enumerate(record[9]):
            pair = None
            pair_evidence = None
            for a, b in combinations(observed, 2):
                av, bv = a["conditions"], b["conditions"]
                if (len(av) != len(record[9]) or len(bv) != len(record[9]) or av[index] is None or bv[index] is None
                        or av[index] == bv[index] or a["result"] == b["result"]):
                    continue
                if all(i == index or x is None or y is None or x == y for i, (x, y) in enumerate(zip(av, bv))):
                    pair = [a["test_id"], b["test_id"]]
                    pair_evidence = [a, b]
                    break
            conditions.append({"condition_id": f"{did}-C{index+1}", "llvm_covered": covered,
                               "observed_independence_pair": pair,
                               "independence_evidence": pair_evidence,
                               "status": "unverified" if validation_issues else "covered" if covered and pair else "gap" if not covered else "unverified",
                               "missing_independence_pair": None if pair else "No attributed pair available",
                               "explanation": "LLVM 3.1.0 condition order; None means skipped/masked. Pair is consistent with observed short-circuit vectors."})
        output.append({"decision_id": did, "source": source, "source_sha256": sha, "span": span,
                       "original_source": str(path), "original_source_sha256": original_sha, "original_span": original_span,
                       "linked_requirements": mapping["requirement_ids"] if mapping else [],
                       "mapping_status": mapping_status, "raw_record": record,
                       "observed_vectors": observed, "conditions": conditions})
    return {"llvm_export_version": report.get("version"), "layout_supported": not validation_issues,
            "validation_issues": validation_issues,
            "method": "LLVM condition flags reconciled with per-test observed vectors; masking-aware compatible pairs",
            "decisions": output}


def reconcile_trace(trace, analysis):
    """Report mapping gaps separately from measured structural-coverage gaps."""
    def contains(decision, gap):
        span = gap.get("span")
        return (span is not None and gap.get("source") == decision["source"]
                and tuple(decision["span"][:2]) <= tuple(span[:2])
                and tuple(span[2:]) <= tuple(decision["span"][2:]))
    decisions = analysis["decisions"]
    trace["gaps"] = [g for g in trace["gaps"] if not any(contains(d, g) for d in decisions)]
    trace["decisions"] = decisions
    for d in decisions:
        if d["mapping_status"] != "reviewed":
            trace["gaps"].append({"decision_id": d["decision_id"], "source": d["source"], "span": d["span"],
                                  "status": "unverified", "explanation": f"Requirement mapping for this decision is {d['mapping_status']}; current approved revisions are required."})
        for c in d["conditions"]:
            if c["status"] != "covered":
                trace["gaps"].append({"decision_id": d["decision_id"], "condition_id": c["condition_id"],
                                      "source": d["source"], "span": d["span"], "linked_requirements": d["linked_requirements"],
                                      "observed_test_ids": sorted({v["test_id"] for v in d["observed_vectors"]}),
                                      "missing_independence_pair": c["missing_independence_pair"],
                                      "status": c["status"], "explanation": c["explanation"]})
    if not analysis["layout_supported"]:
        trace["gaps"].append({"status": "unsupported", "explanation": f"Unsupported or malformed LLVM MC/DC export: {analysis['llvm_export_version']}; inspect mcdc.json validation_issues"})
    return trace

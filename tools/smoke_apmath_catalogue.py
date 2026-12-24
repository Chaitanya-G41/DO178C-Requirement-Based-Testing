"""Exercise all draft AP_Math ABI entries; engineering evidence, NOT approval."""
import argparse
import json
import math
import os
import re
from pathlib import Path

from agent1.core import atomic_json, load_json, now, parse_json, validate_schema
from agent2.core import bind_case, checked, compare, coverage, digest, identifier, local, tools, trace_report
from agent2.mcdc import analyze, project_span, reconcile_trace
from agent2.report import render

ROOT = Path(__file__).resolve().parents[1]


def engineering_vectors():
    """Analytic simple cases, not inferred approvals or an exhaustive specification."""
    rows = []
    def case(req, values, expected, basis, output=None):
        rows.append({"requirement_hint": f"REQ-APMATH-{req:03}", "values": values,
                     "expected": expected, "oracle_basis": basis})
        if output:
            rows[-1]["output"] = output
    case(1, [[0, 0], [3, 4]], 5, "3-4-5 right triangle")
    case(1, [[2, -3], [2, -3]], 0, "Coincident positions")
    case(2, [[0, 0], [1, 0]], 0, "Positive X axis is zero atan2 bearing")
    case(2, [[0, 0], [0, 1]], math.pi/2, "Positive Y axis is pi/2 bearing")
    case(3, [[0, 0], [0, 1]], 9000, "Quarter-turn in centidegrees")
    case(3, [[0, 0], [0, -1]], 27000, "Wrapped negative quarter-turn")
    case(4, [[0, 0, 0]], [6378137, 0, 0], "WGS84 equator, zero longitude and height, semi-major axis in metres")
    case(4, [[0, math.pi/2, 0]], [0, 6378137, 0], "WGS84 equator, longitude pi/2")
    case(5, [[6378137, 0, 0]], [0, 0, 0], "Equatorial semi-major-axis surface point")
    case(5, [[0, 0, 6356752.314245179]], [math.pi/2, 0, 0], "WGS84 north-pole semi-minor-axis surface point")
    for value, expected in [(0, True), (90, True), (-90, True), (90.25, False), (-90.25, False)]:
        case(6, [value], expected, "Float-degree latitude boundary, separate from int32 E7 overload")
    for value, expected in [(0, True), (180, True), (-180, True), (181, False), (-181, False)]:
        case(7, [value], expected, "Float-degree longitude boundary")
    for desired, expected in [(4, 1), (-4, -1), (0, 0)]:
        case(8, [0, desired, 2, .5], expected, "One positive-time jerk-limited step toward target; proposed engineering oracle")
    case(9, [[0, 0], [4, 0], 2, .5], [1, 0], "Axis-aligned unit jerk-step magnitude")
    case(9, [[0, 0], [3, 4], 2, .5], [.6, .8], "Direction-preserving unit step on 3-4-5 vector")
    case(8, [0, 4, 2, .5], 1, "Observed absolute acceleration delta <= jerk_max * dt", "accel_delta_norm")
    case(8, [0, 0, 2, .5], 1, "Zero change also satisfies the jerk-step upper bound", "accel_delta_norm")
    case(9, [[0, 0], [3, 4], 2, .5], 1, "Observed 2D acceleration delta norm <= jerk_max * dt", "accel_delta_norm")
    case(9, [[0, 0], [0, 0], 2, .5], 1, "Zero vector delta satisfies jerk-step upper bound", "accel_delta_norm")
    for enabled, expected in [(True, 2), (False, 10)]:
        case(10, [0, 10, 0, 0, -2, 2, 100, 1, enabled], expected, "Zero velocity correction; feedforward with/without total limiting")
        case(11, [[0, 0], [10, 0], [0, 0], [0, 0], 2, 100, 1, enabled], [expected, 0], "Vector feedforward with zero velocity correction")
        case(13, [0, 0, 10, 0, 0, 0, -2, 2, 2, 100, 1, enabled], expected, "Final angular acceleration only; does not observe internal velocity target")
    case(14, [[0, 0], [3, 4], 2], {"accel": [1.2, 1.6], "return": True}, "Isotropic magnitude limiting without a reference direction")
    case(14, [[0, 0], [0, 2], 2], {"accel": [0, 2], "return": False}, "Already at magnitude limit")
    case(15, [[0, 0], [3, 4], 2], {"accel": [1.2, 1.6], "return": True}, "No-velocity isotropic fallback")
    case(15, [[1, 0], [-3, 4], 2], {"accel": [-2, 0], "return": True}, "Braking priority exhausts the magnitude budget")
    case(15, [[1, 0], [3, 4], 2], {"accel": [0, 2], "return": True}, "Cross-track priority in non-braking regime")
    case(16, [.5, 2, 4, .1], 1, "Linear controller below second-order transition")
    case(16, [-.5, 2, 4, .1], -1, "Negative linear-controller symmetry")
    case(17, [3, 2, 4, .1], math.sqrt(20), "Square-root shaping outside transition; no time-step clipping")
    case(17, [-3, 2, 4, .1], -math.sqrt(20), "Negative square-root-controller symmetry")
    case(18, [[0, 0, 0], 2, 3, 4], 0, "Zero direction has zero allowable magnitude")
    for limits in [(0, 2, 3), (2, 0, 3), (2, 3, 0)]:
        case(19, [[1, 0, 1], *limits], 0, "Any zero axis limit yields zero magnitude")
    case(19, [[3, 0, 4], 2, 3, 4], 10/3, "Normalized horizontal component 3/5 meets horizontal bound first")
    case(20, [0, 0, .5, .4], {"roll_out_rad": 0, "pitch_out_rad": 0}, "Neutral normalized input")
    case(20, [1, 0, .5, .5], {"roll_out_rad": .5, "pitch_out_rad": 0}, "Uncoupled full-roll axis with equal lean limits")
    case(20, [0, 1, .5, .5], {"roll_out_rad": 0, "pitch_out_rad": .5}, "Uncoupled full-pitch axis with equal lean limits")
    return rows


def smoke(root, config_path, llvm_bin, run_id):
    root = root.resolve()
    config = load_json(config_path)
    validate_schema(config, "module-v1.schema.json")
    run = root / "outputs/smoke" / identifier(run_id)
    if run.exists():
        raise ValueError("Use a new engineering run ID")
    run.mkdir(parents=True)
    manifest = {"run_id": run_id, "module": config["module"], "started": now(), "status": "running",
                "scope": "Engineering ABI smoke over exact source excerpts with explicit host substitutions; NOT reviewed project test execution or full native AP_Math",
                "operational_test_approval": False, "config_review_status": config["review_status"],
                "config_sha256": digest(config_path), "implementation_sha256": digest(Path(__file__)), "tools": {}}
    implementations = {name: digest(ROOT / name) for name in ("agent2/core.py", "agent2/mcdc.py", "agent2/report.py",
                       "tools/smoke_apmath_catalogue.py", "tools/prepare_apmath_catalogue.py")}
    manifest["implementation_hashes"] = implementations
    atomic_json(run / "manifest.json", manifest)
    results, tests, profiles = [], [], []
    try:
        atomic_json(run / "config.json", config)
        vectors = engineering_vectors()
        atomic_json(run / "engineering-vectors.json", vectors)
        tracked = {local(root, name): sha for name, sha in config["source_hashes"].items()}
        if any(digest(path) != sha for path, sha in tracked.items()):
            raise ValueError("Catalogue source/config dependency hash changed")
        for mapping in config["source_mappings"]:
            project_span(str(local(root, mapping["generated_source"])),
                         [mapping["generated_first"], 1, mapping["generated_last"], 1], config, root)
        llvm = tools(llvm_bin)
        for name, executable in llvm.items():
            manifest["tools"][name] = checked([executable, "--version"], root, run / f"{name}-version.json")
        versions = [re.search(r"version (\d+\.\d+(?:\.\d+)?)", value) for value in manifest["tools"].values()]
        if any(v is None for v in versions) or len({v.group(1) for v in versions}) != 1:
            raise ValueError("LLVM tool versions do not match")
        binary = run / ("catalogue.exe" if os.name == "nt" else "catalogue")
        checked([llvm["clang++"], "-std=c++17", "-O0", "-g", "-fprofile-instr-generate", "-fcoverage-mapping", "-fcoverage-mcdc",
                 *[local(root, name) for name in config["sources"]], "-o", binary], root, run / "build.json", timeout=180)
        manifest["binary_sha256"] = digest(binary)
        measured = [local(root, name) for name in config["coverage_sources"]]
        entries = set()
        for index, vector in enumerate(vectors, 1):
            tid = f"ENGINEERING-CATALOGUE-{index:03}"
            rid = vector["requirement_hint"]
            binding = config["bindings"][rid]
            output = vector.get("output") or next(iter(binding["comparators"]))
            test = {"test_id": tid, "requirement_id": rid, "initial_state": None, "expected_state_transitions": [],
                    "test_inputs": [{"name": name, "value": value} for name, value in zip(binding["inputs"], vector["values"])],
                    "expected_outputs": [{"name": output, "value": vector["expected"]}]}
            _, args = bind_case(test, config)
            case = run / "tests" / tid
            case.mkdir(parents=True)
            profile = case / "execution.profraw"
            row = {"test_id": tid, "requirement_id": "ENGINEERING-SMOKE", "requirement_hint": rid,
                   "entry": binding["entry"], "status": "error", "oracle_basis": vector["oracle_basis"]}
            env = dict(os.environ, LLVM_PROFILE_FILE=str(profile))
            env["PATH"] = str(Path(llvm["clang++"]).parent) + os.pathsep + env.get("PATH", "")
            try:
                observed = parse_json(checked([binary, binding["entry"], *args], root, case / "process.json", env=env))
                passed = compare(observed[output], vector["expected"], binding["comparators"][output])
                row.update(status="passed" if passed else "failed", expected=vector["expected"], actual=observed[output])
                coverage(binary, [profile], case, llvm, measured)
                profiles.append(profile)
            except (OSError, ValueError, KeyError) as error:
                row.update(status="error", reason=str(error))
            results.append(row)
            entries.add(binding["entry"])
            tests.append({"test_id": tid, "requirement_id": "ENGINEERING-SMOKE", "requirement_revision": "not-operational"})
            atomic_json(run / "results.json", results)
        report = coverage(binary, profiles, run, llvm, measured) if profiles else None
        trace = trace_report(tests, results, report)
        if report:
            analysis = analyze(report, run, config, tests, root)
            atomic_json(run / "mcdc.json", analysis)
            trace = reconcile_trace(trace, analysis)
        trace["scope_note"] = "requirement_hint is an interface hint, not a reviewed requirement-coverage mapping; angular velocity target remains unobserved"
        atomic_json(run / "traceability.json", trace)
        if any(digest(path) != sha for path, sha in tracked.items()) or digest(binary) != manifest["binary_sha256"]:
            raise ValueError("Source or executable changed during engineering run")
        if any(digest(ROOT / name) != sha for name, sha in implementations.items()):
            raise ValueError("Implementation changed during engineering run")
        manifest.update(status="completed" if all(r["status"] == "passed" for r in results) else "completed_with_gaps",
                        passed=sum(r["status"] == "passed" for r in results), total=len(results), distinct_entries=len(entries),
                        coverage_status="unavailable" if report is None else "gaps_remaining" if trace["gaps"] else "no_reported_gaps", reported_gap_count=len(trace["gaps"]))
    except Exception as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        manifest["finished"] = now()
        atomic_json(run / "manifest.json", manifest)
        render(run)
        atomic_json(run / "artifacts.json", {"files": {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*") if p.is_file() and p.name != "artifacts.json"},
                                             "scope": "Unsigned saved engineering evidence inventory"})
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--llvm-bin", type=Path)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    result = smoke(Path.cwd(), args.config, args.llvm_bin, args.run_id)
    print(json.dumps(result, indent=2))
    if result["status"] != "completed":
        parser.exit(1)

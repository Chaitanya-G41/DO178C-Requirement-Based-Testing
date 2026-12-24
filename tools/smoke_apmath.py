"""Real bounded AP_Math compile/execution smoke; does not grant test approval."""
import argparse
import json
import os
from pathlib import Path

from agent1.core import atomic_json, load_json, now
from agent2.core import checked, compare, coverage, digest, identifier, tools
from agent2.mcdc import project_span

ROOT = Path(__file__).resolve().parents[1]


def smoke(llvm_bin, run_id):
    cfg = load_json(ROOT / "outputs/adapters/ap_math/module.draft.json")
    inc = ROOT / "outputs/adapters/ap_math/distance_source.inc"
    provenance = load_json(inc.parent / "provenance.json")
    count = len(inc.read_text(encoding="utf-8").splitlines()) - 1
    mapping = {"generated_source": inc.relative_to(ROOT).as_posix(), "generated_first": 2, "generated_last": count+1,
               "original_source": "data/ardupilot/libraries/AP_Math/location.h", "original_first": provenance["first_line"]}
    project_span(str(inc), [2, 1, count+1, 1], {"source_mappings": [mapping]}, ROOT)
    run = ROOT / "outputs/smoke" / identifier(run_id)
    if run.exists():
        raise ValueError("Use a new smoke run ID")
    run.mkdir(parents=True)
    llvm = tools(llvm_bin)
    for name, sha in cfg["source_hashes"].items():
        if digest(ROOT / name) != sha:
            raise ValueError(f"Changed adapter dependency: {name}")
    binary = run / ("distance.exe" if os.name == "nt" else "distance")
    checked([llvm["clang++"], "-std=c++17", "-O0", "-g", "-fprofile-instr-generate", "-fcoverage-mapping", "-fcoverage-mcdc",
             *[str(ROOT / s) for s in cfg["sources"]], "-o", binary], ROOT, run / "build.json")
    rows, profiles = [], []
    for i, (values, expected) in enumerate([([0,0,3,4],5), ([2,-3,2,-3],0), ([-3,-4,0,0],5)]):
        profile = run / f"vector-{i}.profraw"
        env = dict(os.environ, LLVM_PROFILE_FILE=str(profile))
        env["PATH"] = str(Path(llvm["clang++"]).parent) + os.pathsep + env.get("PATH", "")
        raw = checked([binary, "distance", *map(str, values)], ROOT, run / f"vector-{i}.json", env=env)
        actual = json.loads(raw)["result"]
        rows.append({"inputs": values, "expected": expected, "actual": actual,
                     "passed": compare(actual, expected, {"kind": "approx", "absolute": 1e-6, "relative": 1e-6})})
        profiles.append(profile)
    # LLVM uses the physical included file; #line only changes diagnostics.
    measured_sources = [ROOT / "outputs/adapters/ap_math/distance_source.inc"]
    report = coverage(binary, profiles, run, llvm, measured_sources)
    if not any(Path(f["filename"]).resolve() == measured_sources[0].resolve()
               for group in report["data"] for f in group["files"]):
        raise ValueError("Extracted AP_Math template is absent from coverage")
    if any(digest(ROOT / source) != sha for source, sha in cfg["source_hashes"].items()):
        raise ValueError("AP_Math adapter source changed during execution")
    result = {"timestamp": now(), "scope": "Bounded local AP_Math function with explicit Vector2 dependency substitute",
              "operational_test_approval": False, "binary_sha256": digest(binary), "source_hashes": cfg["source_hashes"],
              "results": rows, "all_passed": all(r["passed"] for r in rows),
              "measured_sources": [str(p) for p in measured_sources],
              "source_mappings": [mapping],
              "mapping_note": "Physical template include maps to original location.h through provenance.json; #line is diagnostic only."}
    atomic_json(run / "result.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--llvm-bin", type=Path); p.add_argument("--run-id", required=True)
    a = p.parse_args()
    result = smoke(a.llvm_bin, a.run_id)
    print(json.dumps(result, indent=2))
    if not result["all_passed"]: p.exit(1)

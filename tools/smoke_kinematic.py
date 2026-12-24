"""Compile exact AP_Math scalar kinematic function/helpers and measure its gaps.

Engineering experiment only. It does not approve or replace Agent 1 candidates.
Negative dir_xy is outside the documented input domain and deliberately omitted;
its condition-independence obligation must remain visible in the coverage report.
"""
import argparse
import json
import os
import re
import shutil
from pathlib import Path

from agent1.core import atomic_json, now
from agent2.core import checked, compare, coverage, digest, identifier, trace_report
from agent2.core import tools as llvm_tools
from agent2.mcdc import analyze, reconcile_trace

ROOT = Path(__file__).resolve().parents[1]


def function_slice(path, signature):
    """Find one explicit signature and balance C++ braces outside comments/strings."""
    text = path.read_text(encoding="utf-8")
    if text.count(signature) != 1:
        raise ValueError(f"Signature missing or ambiguous: {signature}")
    first = text.index(signature)
    opening = text.index("{", first)
    tokens = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]', re.S)
    depth = 0
    for match in tokens.finditer(text, opening):
        if match.group() == "{": depth += 1
        elif match.group() == "}":
            depth -= 1
            if depth == 0:
                line = text[:first].count("\n") + 1
                return f'#line {line} "{path.resolve().as_posix()}"\n' + text[first:match.end()] + "\n"
    raise ValueError("Unbalanced source function")


def smoke(bin_dir, run_id):
    run = ROOT / "outputs/smoke" / identifier(run_id)
    if run.exists(): raise ValueError("Use a new run ID")
    run.mkdir(parents=True)
    llvm = llvm_tools(bin_dir)
    math_dir = ROOT / "data/ardupilot/libraries/AP_Math"
    functions = [
        ("AP_Math.h", "template <typename T>\ninline bool is_positive(const T fVal1)"),
        ("AP_Math.h", "template <typename T>\ninline bool is_negative(const T fVal1)"),
        ("ftype.h", "inline bool is_zero(const float x)"),
        ("AP_Math.h", "static inline constexpr float sq(const float val)"),
        ("AP_Math.cpp", "template <typename T>\nfloat safe_sqrt(const T v)"),
        ("control.cpp", "float kinematic_limit(float dir_xy, float dir_z, float max_xy, float max_z_neg, float max_z_pos)"),
    ]
    sources = {str(math_dir / filename): digest(math_dir / filename) for filename, _ in functions}
    inc = run / "kinematic_source.inc"
    payload, mappings = "", []
    for filename, signature in functions:
        if payload: payload += "\n"
        snippet = function_slice(math_dir / filename, signature)
        original_first = int(re.match(r"#line (\d+)", snippet).group(1))
        first = payload.count("\n") + 2
        count = len(snippet.split("\n", 1)[1].splitlines())
        mappings.append({"generated_source": inc.relative_to(ROOT).as_posix(), "generated_first": first, "generated_last": first+count-1,
                         "original_source": (math_dir / filename).relative_to(ROOT).as_posix(), "original_first": original_first})
        payload += snippet
    inc.write_text(payload, encoding="utf-8")
    atomic_json(run / "source-mappings.json", {"source_mappings": mappings})
    shutil.copy2(ROOT / "modules/ap_math/kinematic_runner.cpp", run / "runner.cpp")
    binary = run / ("kinematic.exe" if os.name == "nt" else "kinematic")
    manifest = {"started": now(), "status": "running", "scope": "Exact local scalar kinematic_limit and math helpers; host source slice",
                "source_hashes": sources, "operational_test_approval": False,
                "generated_hashes": {str(p): digest(p) for p in (inc, run / "runner.cpp")},
                "implementation_sha256": digest(Path(__file__)),
                "dependency_note": "AP_Float has a forward declaration for an unused template trait; no vector/HAL implementation is substituted.",
                "upstream_revision": None}
    atomic_json(run / "manifest.json", manifest)
    try:
        for name, executable in llvm.items():
            checked([executable, "--version"], ROOT, run / f"{name}-version.json")
        checked([llvm["clang++"], "-std=c++17", "-O0", "-g", "-fprofile-instr-generate", "-fcoverage-mapping", "-fcoverage-mcdc",
                 run / "runner.cpp", "-o", binary], ROOT, run / "build.json")
        vectors = [
            ("BASE", [3, 4, 2, 3, 4], 10/3),
            ("ZERO_XY", [3, 4, 0, 3, 4], 0),
            ("ZERO_Z_POS", [3, 4, 2, 3, 0], 0),
            ("ZERO_Z_NEG", [3, 4, 2, 0, 4], 0),
            ("ZERO_DIRECTION", [0, 0, 2, 3, 4], 0),
            ("VERTICAL_POS", [0, 4, 2, 3, 4], 4),
            ("VERTICAL_NEG", [0, -4, 2, 3, 4], 3),
            ("HORIZONTAL", [3, 0, 2, 3, 4], 2),
            ("POS_STEEP", [3, 4, 10, 3, 2], 2.5),
            ("NEG_SHALLOW", [3, -4, 2, 3, 4], 10/3),
            ("NEG_STEEP", [3, -4, 10, 2, 4], 2.5),
        ]
        profiles, tests, results = [], [], []
        for name, values, expected in vectors:
            tid = "SMOKE-KIN-" + name
            case = run / "tests" / tid
            case.mkdir(parents=True)
            profile = case / "execution.profraw"
            env = dict(os.environ, LLVM_PROFILE_FILE=str(profile))
            env["PATH"] = str(Path(llvm["clang++"]).parent) + os.pathsep + env.get("PATH", "")
            actual = json.loads(checked([binary, "kinematic", *map(str, values)], ROOT, case / "process.json", env=env))["result"]
            passed = compare(actual, expected, {"kind": "approx", "absolute": 1e-6, "relative": 1e-6})
            tests.append({"test_id": tid, "requirement_id": "ENGINEERING-SMOKE", "requirement_revision": "not-operational"})
            results.append({"test_id": tid, "requirement_id": "ENGINEERING-SMOKE", "inputs": values, "expected": expected,
                            "actual": actual, "status": "passed" if passed else "failed",
                            "oracle_basis": "Documented axis limits and direction normalization; zero cases from header contract"})
            profiles.append(profile)
            coverage(binary, [profile], case, llvm, [inc])
        atomic_json(run / "results.json", results)
        report = coverage(binary, profiles, run, llvm, [inc])
        analysis = analyze(report, run, {"source_mappings": mappings}, tests, ROOT)
        atomic_json(run / "mcdc.json", analysis)
        trace = reconcile_trace(trace_report(tests, results, report), analysis)
        trace["domain_note"] = "dir_xy >= 0 is documented. Negative-dir_xy behavior lacks an approved oracle; its uncovered independence obligation requires human disposition. No exclusion was automatically granted."
        atomic_json(run / "traceability.json", trace)
        if any(digest(Path(path)) != sha for path, sha in {**sources, **manifest["generated_hashes"]}.items()):
            raise ValueError("Source changed during experiment")
        manifest.update(status="completed" if all(r["status"] == "passed" for r in results) else "failed",
                        passed=sum(r["status"] == "passed" for r in results), total=len(results), binary_sha256=digest(binary),
                        measured_sources=[str(inc)], original_sources=sorted(sources))
    except Exception as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        manifest["finished"] = now()
        atomic_json(run / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--llvm-bin", type=Path); p.add_argument("--run-id", required=True)
    a = p.parse_args()
    result = smoke(a.llvm_bin, a.run_id)
    print(json.dumps(result, indent=2))
    if result["status"] != "completed": p.exit(1)

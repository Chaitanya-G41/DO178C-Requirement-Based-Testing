"""Prepare a bounded AP_Math slice with explicit dependency substitutions.

Extracts a specifically recognized template byte-for-byte. Does not claim a full
ArduPilot build, verified upstream revision, or human approval of the adapter.
"""
import argparse
import json
import re
import shutil
from pathlib import Path

from agent1.core import atomic_json
from agent2.core import digest, local

ROOT = Path(__file__).resolve().parents[1]


def prepare(root=ROOT, destination="outputs/adapters/ap_math"):
    source = root / "data/ardupilot/libraries/AP_Math/location.h"
    data = source.read_text(encoding="utf-8")
    pattern = r"template <typename T>\nfloat get_horizontal_distance\([^\n]+\)\n\{\n    return \(destination - origin\)\.length\(\);\n\}"
    matches = list(re.finditer(pattern, data))
    if len(matches) != 1:
        raise ValueError("AP_Math template changed; inspect and update slice adapter explicitly")
    match = matches[0]
    target = local(root, destination)
    if target.exists():
        raise ValueError("Adapter already exists; preserve it and choose a new source workspace for changed baseline")
    target.mkdir(parents=True)
    for name in ("bridge.cpp", "runner.cpp", "vector_adapter.hpp"):
        shutil.copy2(root / "modules/ap_math" / name, target / name)
    line = data[:match.start()].count("\n") + 1
    inc = target / "distance_source.inc"
    inc.write_text(f'#line {line} "{source.resolve().as_posix()}"\n' + match.group() + "\n", encoding="utf-8")
    paths = [source, inc, *(target / n for n in ("bridge.cpp", "runner.cpp", "vector_adapter.hpp"))]
    config = {"module": "AP_Math-distance-bounded-host-slice", "review_status": "draft", "reviewer": "pending", "review_rationale": "Review Vector2 substitution, float specialization, finite domain and tolerances",
              "sources": [(target / n).relative_to(root).as_posix() for n in ("bridge.cpp", "runner.cpp")],
              "coverage_sources": [inc.relative_to(root).as_posix()],
              "source_mappings": [{"generated_source": inc.relative_to(root).as_posix(), "generated_first": 2,
                                   "generated_last": 2 + match.group().count("\n"),
                                   "original_source": source.relative_to(root).as_posix(), "original_first": line}],
              "include_dirs": [target.relative_to(root).as_posix()],
              "source_hashes": {p.relative_to(root).as_posix(): digest(p) for p in paths},
              "bindings": {"REQ-APMATH-001": {"entry": "distance", "inputs": ["origin", "destination"],
                                                   "comparators": {"result": {"kind": "approx", "absolute": 1e-6, "relative": 1e-6}}}}}
    atomic_json(target / "module.draft.json", config)
    atomic_json(target / "provenance.json", {"original_source": str(source), "sha256": digest(source), "first_line": line,
                "function": "get_horizontal_distance<float>", "dependency_substitutions": ["Vector2<float> subtraction/length via modules/ap_math/vector_adapter.hpp"],
                "scope": "Exact local function template with host dependency substitute; not a full ArduPilot build", "upstream_revision": None})
    return config


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="outputs/adapters/ap_math")
    args = parser.parse_args()
    print(json.dumps(prepare(destination=args.output), indent=2))

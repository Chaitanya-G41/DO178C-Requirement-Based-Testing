"""Cross-platform native Ada/C++ wrapper smoke with preserved logs and vectors."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from agent1.core import atomic_json, load_json, now
from agent2.core import checked, digest, identifier, tools

ROOT = Path(__file__).resolve().parents[1]


def run(llvm_bin, gnat_bin, run_id):
    llvm = tools(llvm_bin)
    gnat = shutil.which("gnatmake", path=str(gnat_bin.resolve())) if gnat_bin else shutil.which("gnatmake")
    if not gnat:
        raise ValueError("GNAT missing; supply --gnat-bin")
    output = ROOT / "outputs/ada" / identifier(run_id)
    if output.exists():
        raise ValueError("Choose a new run ID")
    output.mkdir(parents=True)
    suffix = ".exe" if os.name == "nt" else ""
    slice_dir = ROOT / "outputs/adapters/ap_math"
    cfg = load_json(slice_dir / "module.draft.json")
    for source, sha in cfg["source_hashes"].items():
        if digest(ROOT / source) != sha:
            raise ValueError(f"Adapter source changed: {source}")
    env = dict(os.environ)
    env["PATH"] = str(Path(gnat).resolve().parent) + os.pathsep + str(Path(llvm["clang++"]).parent) + os.pathsep + env.get("PATH", "")
    checked([gnat, "--version"], output, output / "gnat-version.json", env=env)
    checked([llvm["clang++"], "--version"], output, output / "clang-version.json", env=env)
    bridge = output / "bridge.o"
    checked([llvm["clang++"], "-std=c++17", "-c", slice_dir / "bridge.cpp", "-o", bridge], output, output / "bridge-build.json", env=env)
    cpp = output / ("cpp_distance" + suffix)
    ada = output / ("ada_distance" + suffix)
    checked([llvm["clang++"], slice_dir / "runner.cpp", bridge, "-o", cpp], output, output / "cpp-build.json", env=env)
    checked([gnat, f"-I{ROOT / 'modules/ada'}", ROOT / "modules/ada/ada_distance.adb", "-o", ada,
             "-largs", bridge, "-lm"], output, output / "ada-build.json", env=env)
    checked([sys.executable, ROOT / "modules/ada/compare_wrappers.py", cpp, ada, output / "results.json"],
            output, output / "comparison-process.json", env=env)
    result = {"timestamp": now(), "scope": "Ada wrapper calls bounded AP_Math C ABI; engineering smoke, no Ada coverage claim",
              "cpp_sha256": digest(cpp), "ada_sha256": digest(ada), "vectors": load_json(output / "results.json")}
    atomic_json(output / "manifest.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--llvm-bin", type=Path); p.add_argument("--gnat-bin", type=Path); p.add_argument("--run-id", required=True)
    a = p.parse_args()
    print(json.dumps(run(a.llvm_bin, a.gnat_bin, a.run_id), indent=2))

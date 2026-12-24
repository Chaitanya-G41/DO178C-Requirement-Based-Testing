"""Portable, repo-relative offline code/data bundle; excludes local toolchains."""
import argparse
import hashlib
import zipfile
from pathlib import Path

from agent1.core import atomic_json, now
from agent2.core import digest


def package(root, output, include_artifacts=False):
    output = output.resolve()
    if not output.is_relative_to(root.resolve()):
        raise ValueError("Archive must remain inside the project")
    if output.exists():
        raise ValueError("Archive exists; choose a new filename")
    output.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    folders = ["agent1", "agent2", "schemas", "tests", "deployment", "tools", "modules", "wheelhouse", "data/ardupilot", "data/requirements", "data/evidence"]
    if include_artifacts:
        folders += ["outputs/agent1", "outputs/agent2", "outputs/audit", "outputs/adapters", "outputs/fixtures", "outputs/smoke", "outputs/ada", "outputs/verification"]
    for folder in folders:
        for path in (root / folder).rglob("*"):
            artifact = folder.startswith("outputs/")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and (artifact or path.suffix not in (".dll", ".o", ".obj")):
                entries.append(path)
    entries += [root / name for name in ("agent0.py", "agent1.py", "agent2.py", "requirements.txt", "START_HERE.md", "IMPLEMENTATION_STATUS.json") if (root / name).exists()]
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(entries)):
            archive.write(path, path.relative_to(root).as_posix())
    manifest = {"created": now(), "archive": output.name, "sha256": digest(output), "files": len(set(entries)),
                "includes_artifacts": include_artifacts, "note": "Install server-native LLVM/GNAT/Ollama separately. Run tools.map_sources after extraction; preserve original evidence IDs."}
    atomic_json(output.with_suffix(output.suffix + ".manifest.json"), manifest)
    return manifest


if __name__ == "__main__":
    import json
    p = argparse.ArgumentParser(); p.add_argument("output", type=Path); p.add_argument("--include-artifacts", action="store_true")
    a = p.parse_args()
    print(json.dumps(package(Path.cwd().resolve(), a.output, a.include_artifacts), indent=2))

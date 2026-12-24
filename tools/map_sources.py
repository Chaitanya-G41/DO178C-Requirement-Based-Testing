"""Rebind offline copied sources by repository-relative path AND byte digest.

Original citations, evidence IDs and requirement revisions remain unchanged.
"""
import hashlib
from pathlib import Path

from agent1.core import atomic_json, load_json, validate_evidence


def map_sources(root):
    output, missing = {}, []
    for path in sorted((root / "data/evidence").glob("*.json")):
        ev = load_json(path)
        validate_evidence(ev)
        original = ev["citation"]["source"]
        normalized = original.replace("\\", "/")
        index = normalized.find("/data/")
        relative = normalized[index+1:] if index >= 0 else None
        source = (root / relative).resolve() if relative else None
        if source and source.is_relative_to(root.resolve()) and source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == ev["citation"]["sha256"]:
            output[original] = source.relative_to(root).as_posix()
        else:
            missing.append(original)
    destination = root / "data/source-map.json"
    if destination.exists():
        raise ValueError("Source map exists; preserve/review it before creating a replacement")
    atomic_json(destination, output)
    return {"mapped": len(output), "missing": sorted(set(missing))}


if __name__ == "__main__":
    import json
    print(json.dumps(map_sources(Path.cwd().resolve()), indent=2))

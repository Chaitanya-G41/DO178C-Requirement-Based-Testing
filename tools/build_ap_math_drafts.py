"""Create Agent 1 draft records from cited AP_Math header comments."""
import hashlib
import json
import re
from pathlib import Path

from agent1.core import atomic_json, content_revision, ears_structure_errors, validate_evidence, validate_schema

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/ardupilot/libraries/AP_Math"
OUTPUT = ROOT / "data/requirements/ap_math_drafts"
# The enclosing project's Git HEAD is not an ArduPilot revision.
REVISION = None

SOURCES = [
    ("location.h", 12, 15), ("location.h", 20, 21), ("location.h", 23, 24),
    ("location.h", 26, 29), ("location.h", 31, 34), ("location.h", 36, 39),
    ("location.h", 36, 40), ("control.h", 55, 59), ("control.h", 62, 66),
    ("control.h", 72, 81), ("control.h", 83, 92), ("control.h", 120, 131),
    ("control.h", 120, 131), ("control.h", 133, 142), ("control.h", 144, 153),
    ("control.h", 155, 160), ("control.h", 155, 160), ("control.h", 193, 209),
    ("control.h", 193, 209), ("control.h", 247, 252),
]


def requirement_table(root=ROOT):
    """Use the checked-in table on fresh clones; preserve local archive support."""
    candidates = [root / "docs/AP_MATH_REQUIREMENTS.md",
                  root.parent / "DO178C-Requirement-Based-Testing-markdown-archive/docs/AP_MATH_REQUIREMENTS.md"]
    for table in candidates:
        if table.is_file():
            return table
    raise FileNotFoundError("AP_Math requirement table is absent from docs/ and the optional local archive")


def main():
    table = requirement_table()
    rows = re.findall(r"^\| (REQ-APMATH-\d{3}) \| ([^|]+) \| `([^`]+)` \| ([^|]+) \|", table.read_text(encoding="utf-8"), re.M)
    if len(rows) != len(SOURCES):
        raise ValueError("Requirement table and source map differ")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for (identifier, pattern, function, statement), (filename, first, last) in zip(rows, SOURCES, strict=True):
        path = SOURCE / filename
        lines = path.read_text(encoding="utf-8").splitlines()
        excerpt = "\n".join(lines[first - 1:last])
        citation = {"source": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "revision": REVISION, "kind": "line", "first": first, "last": last}
        evidence_id = hashlib.sha256(json.dumps([citation, excerpt], sort_keys=True).encode()).hexdigest()
        evidence = {"evidence_id": evidence_id, "citation": citation, "excerpt": excerpt,
                    "score": 0.0, "source_category": "interface_documentation"}
        validate_evidence(evidence)
        atomic_json(ROOT / "data/evidence" / f"{evidence_id}.json", evidence)
        trigger = statement.split(",", 1)[0] if pattern in {"Event-driven", "State-driven", "Unwanted behavior", "Optional feature"} else None
        record = {"schema_version": "1.0.0", "requirement_id": identifier,
                  "source_requirement": excerpt,
                  "source_references": [{"source": citation["source"], "location": f"line {first}-{last}", "revision": REVISION}],
                  "proposed_ears_statement": statement, "approved_ears_statement": None,
                  "ears_pattern": pattern.lower().replace("-", "_").replace(" ", "_"),
                  "trigger_or_state": trigger, "conditions": [], "required_response": statement.split(" shall ", 1)[1],
                  "evidence_ids": [evidence_id], "assumptions": [],
                  "unresolved_information": ["Human confirmation of intended behavior, input domain, and numerical tolerance is required.",
                                             "Upstream ArduPilot revision is unverified; evidence identifies local files by SHA-256.",
                                             f"Mapped source function: {function}"],
                  "review_status": "draft", "review_history": [], "revision": ""}
        record["revision"] = content_revision(record)
        validate_schema(record, "requirement-v1.schema.json")
        errors = ears_structure_errors(record)
        if errors:
            raise ValueError(f"{identifier}: {errors}")
        target = OUTPUT / f"{identifier}.json"
        if target.exists():
            previous = json.loads(target.read_text(encoding="utf-8"))
            if previous["review_status"] != "draft" or previous["review_history"]:
                raise ValueError(f"Refusing to overwrite reviewed requirement: {identifier}")
            if previous != record:
                atomic_json(ROOT / "data/requirements/history" / identifier / f"{previous['revision']}.json", previous)
        atomic_json(target, record)
    print(f"Validated {len(rows)} draft Agent 1 requirements in {OUTPUT}")


if __name__ == "__main__":
    main()

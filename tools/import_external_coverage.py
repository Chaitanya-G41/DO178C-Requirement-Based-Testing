"""Import reviewed LDRA (or other tool) normalization alongside its raw report.

This does not assume a proprietary export format or grant a software license.
An analyst maps the actual vendor report to the documented common JSON contract.
"""
import argparse
import json
import shutil
from pathlib import Path

from agent1.core import atomic_json, load_json, now, validate_schema
from agent2.core import digest, identifier


def ingest(raw, normalized, output):
    document = load_json(normalized)
    validate_schema(document, "external-coverage-v1.schema.json")
    if digest(raw) != document["raw_report_sha256"]:
        raise ValueError("Raw report does not match the reviewed normalization")
    if output.exists():
        raise ValueError("Import directory already exists")
    output.mkdir(parents=True)
    shutil.copy2(raw, output / ("vendor-report" + raw.suffix))
    atomic_json(output / "normalized.json", document)
    atomic_json(output / "import.json", {"timestamp": now(), "normalization_sha256": digest(normalized), "raw_sha256": digest(raw)})
    return document


def compare_reports(left, right):
    a, b = load_json(left), load_json(right)
    for doc in (a, b):
        validate_schema(doc, "external-coverage-v1.schema.json")
    if a["source_sha256"] != b["source_sha256"] or a["suite_sha256"] != b["suite_sha256"] or a["mcdc_variant"] != b["mcdc_variant"]:
        raise ValueError("Comparison requires identical source/suite identity and MC/DC variant")
    key = lambda x: (tuple(x["span"]), x["condition_index"])
    ar, br = {key(r): r for r in a["conditions"]}, {key(r): r for r in b["conditions"]}
    return {"tools": [a["tool"], b["tool"]], "agreements": sum(ar[k]["status"] == br[k]["status"] for k in ar.keys() & br.keys()),
            "differences": [{"span": list(k[0]), "condition_index": k[1], "left": ar.get(k), "right": br.get(k)}
                            for k in sorted(ar.keys() | br.keys()) if ar.get(k, {}).get("status") != br.get(k, {}).get("status")],
            "note": "Compare raw evidence for disagreements; matching totals alone do not validate either tool."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("import"); s.add_argument("raw", type=Path); s.add_argument("normalized", type=Path); s.add_argument("output", type=Path)
    s = sub.add_parser("compare"); s.add_argument("left", type=Path); s.add_argument("right", type=Path); s.add_argument("output", type=Path)
    a = p.parse_args()
    try:
        if a.command == "import":
            result = ingest(a.raw, a.normalized, a.output)
        else:
            if a.output.exists(): raise ValueError("Output exists")
            result = compare_reports(a.left, a.right)
            atomic_json(a.output, result)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as error:
        p.exit(1, str(error) + "\n")

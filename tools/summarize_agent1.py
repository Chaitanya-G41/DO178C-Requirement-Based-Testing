"""Compute transparent generation/review counts without changing any review."""
import argparse
import json
from pathlib import Path
from statistics import median

from agent1.core import load_json


def summarize(run):
    raw = [load_json(p) for p in sorted((run / "raw_responses").glob("*.json"))]
    attempts = {}
    for item in raw:
        attempts.setdefault(item["attempt_id"], []).append(item)
    valid = sum(any(x.get("valid") for x in values) for values in attempts.values())
    candidates = [load_json(p) for p in sorted((run / "candidates").glob("*.json"))]
    reviews = [r for p in sorted((run / "reviews").glob("*.json")) if not (r := load_json(p)).get("invalidated_by_edit")]
    latencies = [next(x["latency_seconds"] for x in rows if "latency_seconds" in x) for rows in attempts.values()]
    return {"run": run.name, "attempts": len(attempts), "valid_candidates": valid, "invalid_attempts": len(attempts)-valid,
            "schema_validity_rate": None if not attempts else valid/len(attempts),
            "review_counts": {k: sum(r["quality"] == k for r in reviews) for k in ("correct", "wrong", "incomplete")},
            "unreviewed_candidates": len({t["test_id"] for t in candidates} - {r["test_id"] for r in reviews}),
            "ready_candidates": sum(t["execution_readiness"] == "ready" for t in candidates),
            "latency_median_seconds": median(latencies) if latencies else None,
            "methods": sorted({t["generation_metadata"].get("method", t["generation_metadata"]["model"]) for t in candidates}),
            "note": "Human repair/review time must be measured separately; no correctness is inferred from schema validity."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("run", type=Path); a = p.parse_args()
    print(json.dumps(summarize(a.run), indent=2))

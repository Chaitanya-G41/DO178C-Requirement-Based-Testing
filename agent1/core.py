"""Core validation, persistence, prompting, generation, review, and export."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import tempfile
import time
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas"
SUPPORTED_PATTERNS = {
    "ubiquitous", "event_driven", "state_driven", "optional_feature",
    "unwanted_behavior", "combined",
}
REVIEW_STATUSES = {"draft", "approved", "rejected", "clarification_required"}


class Agent1Error(ValueError):
    """A deterministic Agent 1 validation or workflow error."""


class InferenceClient(Protocol):
    def generate(self, model: str, prompt: str, schema: dict[str, Any]) -> tuple[str, dict[str, Any]]: ...


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def validate_schema(instance: Any, schema_name: str) -> None:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as error:
        raise Agent1Error("jsonschema is required; install requirements.txt") from error
    schema = load_json(SCHEMA_DIR / schema_name)
    errors = sorted(Draft202012Validator(schema).iter_errors(instance), key=lambda e: list(e.path))
    if errors:
        details = "; ".join(f"{'/'.join(map(str, e.path)) or '$'}: {e.message}" for e in errors)
        raise Agent1Error(f"Schema validation failed: {details}")


def content_revision(record: dict[str, Any]) -> str:
    copy = deepcopy(record)
    copy.pop("revision", None)
    return hashlib.sha256(json.dumps(copy, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]


def draft_requirement(requirement_id: str, proposed_statement: str, pattern: str,
                      required_response: str, evidence: list[dict[str, Any]],
                      trigger_or_state: str | None = None,
                      conditions: list[str] | None = None) -> dict[str, Any]:
    """Create an unapproved, provenance-preserving EARS draft from inspected evidence."""
    if not evidence:
        raise Agent1Error("At least one inspected evidence record is required")
    for item in evidence:
        validate_evidence(item)
    record = {
        "schema_version": "1.0.0", "requirement_id": requirement_id,
        "source_requirement": "\n\n".join(item["excerpt"] for item in evidence),
        "source_references": [{
            "source": item["citation"]["source"],
            "location": f"{item['citation']['kind']} {item['citation']['first']}-{item['citation']['last']}",
            "revision": item["citation"]["revision"],
        } for item in evidence],
        "proposed_ears_statement": proposed_statement, "approved_ears_statement": None,
        "ears_pattern": pattern, "trigger_or_state": trigger_or_state,
        "conditions": conditions or [], "required_response": required_response,
        "evidence_ids": [item["evidence_id"] for item in evidence], "assumptions": [],
        "unresolved_information": ["Human review of intended behavior and source authority is required."],
        "review_status": "draft", "review_history": [], "revision": "AUTO",
    }
    record["revision"] = content_revision(record)
    return record


def validate_evidence(item: dict[str, Any]) -> None:
    validate_schema(item, "agent0-evidence-v1.schema.json")
    citation = item["citation"]
    identity = json.dumps([citation, item["excerpt"]], sort_keys=True).encode("utf-8")
    expected = hashlib.sha256(identity).hexdigest()
    if item["evidence_id"] != expected:
        raise Agent1Error(f"Invalid Agent 0 evidence ID: {item['evidence_id']}")
    source = Path(citation["source"])
    if source.exists() and source.is_file():
        actual = hashlib.sha256(source.read_bytes()).hexdigest()
        if actual != citation["sha256"]:
            raise Agent1Error(f"Evidence source digest mismatch: {source}")


def ears_structure_errors(record: dict[str, Any]) -> list[str]:
    statement = record.get("approved_ears_statement") or record.get("proposed_ears_statement", "")
    pattern = record.get("ears_pattern")
    low = statement.casefold()
    errors: list[str] = []
    if pattern not in SUPPORTED_PATTERNS:
        errors.append("unsupported EARS pattern")
    if " shall " not in f" {low} ":
        errors.append("statement must contain 'shall'")
    if pattern == "event_driven" and not low.startswith("when "):
        errors.append("event-driven statement must start with 'When'")
    if pattern == "state_driven" and not low.startswith("while "):
        errors.append("state-driven statement must start with 'While'")
    if pattern == "optional_feature" and not low.startswith("where "):
        errors.append("optional-feature statement must start with 'Where'")
    if pattern == "unwanted_behavior" and not low.startswith("if "):
        errors.append("unwanted-behavior statement must start with 'If'")
    if pattern == "ubiquitous" and any(low.startswith(x) for x in ("when ", "while ", "where ", "if ")):
        errors.append("ubiquitous statement must not use an event/state/feature/fault prefix")
    return errors


def save_requirement(store: Path, record: dict[str, Any]) -> Path:
    validate_schema(record, "requirement-v1.schema.json")
    errors = ears_structure_errors(record)
    if errors:
        raise Agent1Error("; ".join(errors))
    expected = content_revision(record)
    if record["revision"] != expected:
        raise Agent1Error(f"Requirement revision must be {expected}")
    path = store / "data/requirements/records" / f"{record['requirement_id']}.json"
    if path.exists():
        old = load_json(path)
        history = store / "data/requirements/history" / record["requirement_id"]
        atomic_json(history / f"{old['revision']}.json", old)
    atomic_json(path, record)
    return path


def review_requirement(store: Path, requirement_id: str, decision: str, reviewer: str,
                       rationale: str, edited_statement: str | None = None) -> dict[str, Any]:
    if decision not in REVIEW_STATUSES - {"draft"}:
        raise Agent1Error("Decision must be approved, rejected, or clarification_required")
    path = store / "data/requirements/records" / f"{requirement_id}.json"
    record = load_json(path)
    if edited_statement:
        record["approved_ears_statement"] = edited_statement
    if decision == "approved" and not record.get("approved_ears_statement"):
        record["approved_ears_statement"] = record["proposed_ears_statement"]
    record["review_status"] = decision
    record.setdefault("review_history", []).append({
        "decision": decision, "reviewer": reviewer, "rationale": rationale, "timestamp": now()
    })
    record["revision"] = content_revision(record)
    save_requirement(store, record)
    return record


def prompt_for(requirement: dict[str, Any], evidence: list[dict[str, Any]], design_context: str = "") -> str:
    if requirement["review_status"] != "approved":
        raise Agent1Error("Only human-approved requirements may enter generation")
    for item in evidence:
        validate_evidence(item)
    allowed = set(requirement["evidence_ids"])
    supplied = {item["evidence_id"] for item in evidence}
    if not supplied or not supplied <= allowed:
        raise Agent1Error("Supplied evidence must be non-empty and referenced by the requirement")
    evidence_text = "\n\n".join(
        f"EVIDENCE {e['evidence_id']} ({e['source_category']}):\n{e['excerpt']}" for e in evidence
    )
    pattern_guidance = {
        "ubiquitous": "Exercise the unconditional required response.",
        "event_driven": "Consider trigger-present and trigger-absent cases. Do not invent behavior when no trigger occurs; flag unspecified responses.",
        "state_driven": "Consider cases inside and outside the specified state. Flag unspecified responses or state boundaries.",
        "optional_feature": "Consider enabled and disabled configurations. Flag unspecified disabled behavior rather than inferring the inverse response.",
        "unwanted_behavior": "Trigger the unwanted condition without inventing recovery behavior.",
        "combined": "Represent every stated trigger, state, and condition explicitly.",
    }[requirement["ears_pattern"]]
    return f"""You generate one candidate requirements-based test case. This is not execution or coverage evidence.
Use only the approved requirement and cited evidence. Never infer intended behavior solely from implementation context.
Do not invent facts. Put unresolved matters in missing_information or assumptions. Return JSON only, matching the supplied schema.
Use concrete inputs and requirement-derived expected results. Consider normal-range, boundary and robustness scenarios where supported. Flag missing limits, tolerances and oracles. Every generated test must have review_status pending.
EARS pattern: {requirement['ears_pattern']}
Pattern-specific instruction: {pattern_guidance}
Requirement ID: {requirement['requirement_id']}
Requirement revision: {requirement['revision']}
Approved requirement: {requirement['approved_ears_statement']}
Approved design/interface context: {design_context or 'None supplied'}

{evidence_text}
"""


def generate_candidate(store: Path, requirement: dict[str, Any], evidence: list[dict[str, Any]],
                       client: InferenceClient, model: str, run_id: str,
                       design_context: str = "") -> dict[str, Any]:
    prompt = prompt_for(requirement, evidence, design_context)
    schema = load_json(SCHEMA_DIR / "test-case-v1.schema.json")
    attempt_id = f"ATT-{uuid.uuid4().hex[:12]}"
    raw_dir = store / "outputs/agent1/runs" / run_id / "raw_responses"
    started = time.monotonic()
    raw = ""
    try:
        raw, metadata = client.generate(model, prompt, schema)
        latency = time.monotonic() - started
        atomic_json(raw_dir / f"{attempt_id}.json", {
            "attempt_id": attempt_id, "requirement_id": requirement["requirement_id"],
            "model": model, "prompt": prompt, "raw_response": raw,
            "latency_seconds": latency, "metadata": metadata, "timestamp": now(), "valid": False,
        })
        candidate = json.loads(raw)
        candidate["generation_metadata"].update({
            "attempt_id": attempt_id, "run_id": run_id, "model": model,
            "latency_seconds": latency,
        })
        validate_schema(candidate, "test-case-v1.schema.json")
        # Review decisions belong to the human workflow, never to inference.
        candidate["review_status"] = "pending"
        if candidate["missing_information"]:
            candidate["execution_readiness"] = "blocked_missing_information"
        elif candidate["assumptions"]:
            candidate["execution_readiness"] = "blocked_ambiguity"
        if candidate["requirement_id"] != requirement["requirement_id"] or candidate["requirement_revision"] != requirement["revision"]:
            raise Agent1Error("Candidate requirement identity does not match the approved input")
        if not set(candidate["evidence_ids"]) <= {e["evidence_id"] for e in evidence}:
            raise Agent1Error("Candidate cites evidence that was not supplied")
        candidate_path = store / "outputs/agent1/runs" / run_id / "candidates" / f"{candidate['test_id']}.json"
        if candidate_path.exists():
            raise Agent1Error(f"Duplicate test ID: {candidate['test_id']}")
        atomic_json(candidate_path, candidate)
        raw_record = load_json(raw_dir / f"{attempt_id}.json")
        raw_record["valid"] = True
        atomic_json(raw_dir / f"{attempt_id}.json", raw_record)
        return candidate
    except Exception as error:
        latency = time.monotonic() - started
        failure = raw_dir / f"{attempt_id}.failure.json"
        atomic_json(failure, {"attempt_id": attempt_id, "requirement_id": requirement.get("requirement_id"),
                              "model": model, "raw_response": raw, "error": str(error),
                              "latency_seconds": latency, "timestamp": now(), "valid": False})
        raise


def review_candidate(store: Path, run_id: str, test_id: str, quality: str, disposition: str,
                     reviewer: str, rationale: str) -> dict[str, Any]:
    if quality not in {"correct", "wrong", "incomplete"}:
        raise Agent1Error("Quality must be correct, wrong, or incomplete")
    if disposition not in {"approved", "rejected", "requires_revision"}:
        raise Agent1Error("Invalid disposition")
    source = store / "outputs/agent1/runs" / run_id / "candidates" / f"{test_id}.json"
    candidate = load_json(source)
    review = {"test_id": test_id, "run_id": run_id, "quality": quality, "disposition": disposition,
              "reviewer": reviewer, "rationale": rationale, "timestamp": now()}
    atomic_json(store / "outputs/agent1/runs" / run_id / "reviews" / f"{test_id}.json", review)
    candidate["review_status"] = disposition
    bucket = "approved" if disposition == "approved" else "rejected"
    atomic_json(store / "outputs/agent1/runs" / run_id / bucket / f"{test_id}.json", candidate)
    return review


def export_run(store: Path, run_id: str) -> dict[str, Any]:
    run = store / "outputs/agent1/runs" / run_id
    approved = [load_json(p) for p in sorted((run / "approved").glob("*.json"))]
    reviews = [load_json(p) for p in sorted((run / "reviews").glob("*.json"))]
    raws = [load_json(p) for p in sorted((run / "raw_responses").glob("*.json"))]
    by_attempt = {}
    for raw in raws:
        by_attempt[raw.get("attempt_id")] = raw
    attempts = len(by_attempt)
    valid = sum(any(r.get("valid") is True for r in raws if r.get("attempt_id") == attempt) for attempt in by_attempt)
    qualities = {name: sum(r["quality"] == name for r in reviews) for name in ("correct", "wrong", "incomplete")}
    latencies = [float(r["latency_seconds"]) for r in by_attempt.values() if "latency_seconds" in r]
    approved_inputs = len({r.get("requirement_id") for r in raws if r.get("requirement_id")})
    report = {"run_id": run_id, "approved_input_requirements": approved_inputs,
              "generation_attempts": attempts, "valid_json_outputs": valid,
              "invalid_json_outputs": attempts - valid, **{f"{k}_candidates": v for k, v in qualities.items()},
              "human_approved": len(approved), "human_approval_rate": len(approved) / attempts if attempts else 0,
              "evidence_reference_validity_rate": valid / attempts if attempts else 0,
              "average_generation_latency_seconds": sum(latencies) / len(latencies) if latencies else None,
              "approved_tests": approved}
    atomic_json(run / "exports/agent2-tests.json", {"schema_version": "1.0.0", "tests": approved})
    atomic_json(run / "exports/evaluation.json", report)
    csv_path = run / "exports/reviews.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["test_id", "run_id", "quality", "disposition", "reviewer", "rationale", "timestamp"])
        writer.writeheader(); writer.writerows(reviews)
    return report

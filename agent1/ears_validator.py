"""Offline structural validation of draft EARS records; never grants approval."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re

from .core import Agent1Error, atomic_json, content_revision, load_json, validate_schema

PREFIXES = {"when": "event_driven", "while": "state_driven",
            "if": "unwanted_behavior", "where": "optional_feature"}
AMBIGUOUS = re.compile(
    r"\b(?:appropriate|appropriately|adequate|quickly|normally|as needed|"
    r"if necessary|where possible|etc|TBD|TBC|accepted range)\b|\.\.\.", re.I)


def extract(statement):
    """Recognize the five simple patterns, including optional 'then' after If."""
    errors = []
    parts = {"pattern": None, "trigger": None, "condition_or_state": None,
             "system": None, "expected_response": None}
    if not isinstance(statement, str) or not statement.strip():
        return parts, ["proposed_ears_statement: provide a non-empty requirement statement."]
    text = statement.strip()
    first = text.split()[0].lower()
    parts["pattern"] = PREFIXES.get(first, "ubiquitous")
    if first in PREFIXES:
        if "," not in text:
            return parts, ["Separate the trigger/condition from the system response with a comma."]
        clause, text = text.split(",", 1)
        condition = clause[len(first):].strip()
        if not condition:
            errors.append("The trigger, state or feature condition must not be empty.")
        key = "trigger" if first == "when" else "condition_or_state"
        parts[key] = condition
        text = text.strip()
        if first == "if":
            text = re.sub(r"^then\s+", "", text, flags=re.I)
    if len(re.findall(r"\bshall\b", text, re.I)) != 1:
        errors.append("Specify exactly one 'shall' response per requirement.")
        return parts, errors
    subject, response = re.split(r"\bshall\b", text, maxsplit=1, flags=re.I)
    subject, response = subject.strip(), response.strip()
    if not subject or not re.search(r"\w", subject):
        errors.append("Name the system before 'shall' (for example AP_Math).")
    if not response or not re.search(r"\w", response):
        errors.append("Provide an observable expected response after 'shall'.")
    if re.search(r"\b(?:when|while|where|if|then)\b", subject, re.I):
        errors.append("Nested or combined EARS clauses are unsupported; split into simple requirements.")
    if parts["pattern"] == "ubiquitous" and "," in subject:
        errors.append("Unrecognized conditional prefix; use When, While, If or Where.")
    parts.update(system=subject, expected_response=response)
    return parts, errors


def validate_record(record):
    """Return errors, warnings and a schema-compatible draft with extracted fields."""
    result = {"requirement_id": None, "valid": False, "errors": [], "warnings": [],
              "components": None, "saved": None}
    if not isinstance(record, dict):
        result["errors"].append("Each requirement must be a JSON object.")
        return result, None
    result["requirement_id"] = record.get("requirement_id")
    parts, errors = extract(record.get("proposed_ears_statement"))
    result["components"] = parts
    result["errors"].extend(errors)
    if record.get("ears_pattern") != parts["pattern"]:
        result["errors"].append(f"ears_pattern: declared {record.get('ears_pattern')!r}, detected {parts['pattern']!r}.")
    if record.get("review_status") != "draft" or record.get("approved_ears_statement") is not None or record.get("review_history"):
        result["errors"].append("Only unreviewed drafts may be saved by this validator; reviewed records and history must use the review workflow.")
    candidate = deepcopy(record)
    # These schema fields are derived, not changes to the requirement wording.
    candidate["trigger_or_state"] = parts["trigger"] or parts["condition_or_state"]
    candidate["conditions"] = [parts["condition_or_state"]] if parts["condition_or_state"] else []
    candidate["required_response"] = parts["expected_response"] or ""
    candidate["revision"] = content_revision(candidate)
    try:
        validate_schema(candidate, "requirement-v1.schema.json")
    except Agent1Error as error:
        result["errors"].append(str(error))
    references = record.get("source_references")
    if isinstance(references, list):
        for index, ref in enumerate(references):
            if isinstance(ref, dict):
                for field in ("source", "location"):
                    if not isinstance(ref.get(field), str) or not ref[field].strip():
                        result["errors"].append(f"source_references[{index}].{field}: provide a non-empty supporting reference.")
    matches = sorted(set(AMBIGUOUS.findall(record.get("proposed_ears_statement", "")))) if isinstance(record.get("proposed_ears_statement"), str) else []
    if matches:
        result["warnings"].append("Potentially ambiguous wording: " + ", ".join(matches) + ". Define measurable behavior before human approval.")
    if record.get("unresolved_information"):
        result["warnings"].append("Unresolved information remains; structural validation does not resolve it.")
    result["valid"] = not result["errors"]
    return result, candidate if result["valid"] else None


def validate_files(paths, store):
    """Accept object/array JSON files or directories; reject every duplicate ID."""
    entries = []
    for path in paths:
        files = sorted(path.glob("*.json")) if path.is_dir() else [path]
        if not files:
            entries.append((str(path), None, "No JSON files found."))
        for source in files:
            try:
                data = load_json(source)
                records = data if isinstance(data, list) else [data]
                if not records:
                    entries.append((str(source), None, "Requirement batch is empty."))
                entries.extend((str(source), record, None) for record in records)
            except (OSError, ValueError) as error:
                entries.append((str(source), None, f"Unable to read JSON: {error}"))
    counts = Counter(r.get("requirement_id") for _, r, _ in entries
                     if isinstance(r, dict) and isinstance(r.get("requirement_id"), str))
    results = []
    for source, record, read_error in entries:
        result, candidate = validate_record(record)
        result["input"] = source
        if read_error:
            result["errors"] = [read_error]
        identifier = result["requirement_id"]
        if isinstance(identifier, str) and counts[identifier] > 1:
            result["errors"].append("Duplicate requirement ID in this batch; assign distinct IDs or submit one corrected version.")
        result["valid"] = not result["errors"]
        if result["valid"]:
            # Immutable revision-addressed staging; canonical records are never touched.
            destination = store / "data/requirements/validated" / identifier / f"{candidate['revision']}.json"
            if destination.exists() and load_json(destination) != candidate:
                result["errors"].append("Saved revision conflicts with this content; existing file preserved.")
                result["valid"] = False
            else:
                if not destination.exists():
                    atomic_json(destination, candidate)
                result["saved"] = str(destination)
                canonical = store / "data/requirements/records" / f"{identifier}.json"
                if canonical.exists():
                    result["warnings"].append("An existing canonical record has this ID; it was preserved. This is a separate pending draft revision.")
        results.append(result)
    report = {"validator_version": "1.0.0", "valid_count": sum(r["valid"] for r in results),
              "invalid_count": sum(not r["valid"] for r in results),
              "review_status": "Pending Human Review", "results": results}
    report_id = content_revision(report)
    atomic_json(store / "outputs/agent1/validation" / f"{report_id}.json", report)
    return report

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from agent1.core import (Agent1Error, content_revision, draft_requirement, ears_structure_errors, export_run,
                         generate_candidate, load_json, prompt_for, review_candidate,
                         review_requirement, save_requirement, validate_evidence)


class MockClient:
    def __init__(self, response): self.response = response
    def generate(self, model, prompt, schema): return json.dumps(self.response), {"mock": True}


def evidence(source: Path):
    citation = {"source": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "revision": "abc123", "kind": "line", "first": 1, "last": 1}
    excerpt = source.read_text(encoding="utf-8")
    eid = hashlib.sha256(json.dumps([citation, excerpt], sort_keys=True).encode()).hexdigest()
    return {"evidence_id": eid, "citation": citation, "excerpt": excerpt, "score": 0.1,
            "source_category": "interface_documentation"}


def requirement(eid, status="draft"):
    record = {"schema_version": "1.0.0", "requirement_id": "REQ-DEMO-001",
              "source_requirement": "When commanded, the unit returns true.",
              "source_references": [{"source": "fixture", "location": "line 1", "revision": "abc123"}],
              "proposed_ears_statement": "When a valid command is received, the unit shall return true.",
              "approved_ears_statement": "When a valid command is received, the unit shall return true." if status == "approved" else None,
              "ears_pattern": "event_driven", "trigger_or_state": "valid command", "conditions": [],
              "required_response": "return true", "evidence_ids": [eid], "assumptions": [],
              "unresolved_information": [], "review_status": status, "review_history": [], "revision": "AUTO"}
    record["revision"] = content_revision(record)
    return record


def candidate(req, eid):
    return {"schema_version": "1.0.0", "test_id": "TEST-DEMO-001", "requirement_id": req["requirement_id"],
            "requirement_revision": req["revision"], "test_objective": "Verify response", "preconditions": [],
            "initial_state": None, "test_inputs": [{"name": "command", "value": "valid", "units": None, "justification": "Trigger"}],
            "execution_steps": ["Issue the valid command"],
            "expected_outputs": [{"name": "return", "value": True, "units": None, "basis": "Approved requirement"}],
            "expected_state_transitions": [], "test_category": "normal_range", "evidence_ids": [eid],
            "assumptions": [], "missing_information": [], "rationale": "Exercises required response",
            "review_status": "pending", "execution_readiness": "ready",
            "generation_metadata": {"attempt_id": "MODEL-PLACEHOLDER", "run_id": "MODEL-PLACEHOLDER", "model": "MODEL-PLACEHOLDER", "prompt_template_version": "1.0.0", "latency_seconds": 0}}


class Agent1Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.store = Path(self.temp.name)
        self.source = self.store / "source.txt"; self.source.write_text("Documented behavior.", encoding="utf-8")
        self.ev = evidence(self.source)
    def tearDown(self): self.temp.cleanup()

    def test_evidence_integrity(self):
        validate_evidence(self.ev)
        bad = dict(self.ev); bad["evidence_id"] = "0" * 64
        with self.assertRaises(Agent1Error): validate_evidence(bad)

    def test_ears_structure(self):
        self.assertEqual([], ears_structure_errors(requirement(self.ev["evidence_id"])))
        bad = requirement(self.ev["evidence_id"]); bad["proposed_ears_statement"] = "The unit shall respond."
        self.assertIn("event-driven statement must start with 'When'", ears_structure_errors(bad))

    def test_evidence_to_unapproved_draft(self):
        record = draft_requirement("REQ-DEMO-002", "When commanded, the unit shall respond.",
                                   "event_driven", "respond", [self.ev], "commanded")
        self.assertEqual("draft", record["review_status"])
        self.assertIsNone(record["approved_ears_statement"])
        self.assertEqual(self.ev["evidence_id"], record["evidence_ids"][0])

    def test_review_preserves_history_and_blocks_unapproved(self):
        req = requirement(self.ev["evidence_id"]); save_requirement(self.store, req)
        with self.assertRaises(Agent1Error): prompt_for(req, [self.ev])
        approved = review_requirement(self.store, req["requirement_id"], "approved", "human", "Grounded")
        self.assertEqual("approved", approved["review_status"]); self.assertEqual(1, len(approved["review_history"]))
        self.assertTrue((self.store / "data/requirements/history" / req["requirement_id"] / f"{req['revision']}.json").exists())

    def test_generation_review_and_agent2_export(self):
        req = requirement(self.ev["evidence_id"], "approved"); save_requirement(self.store, req)
        result = generate_candidate(self.store, req, [self.ev], MockClient(candidate(req, self.ev["evidence_id"])), "qwen-mock", "run-1")
        self.assertEqual("TEST-DEMO-001", result["test_id"])
        review_candidate(self.store, "run-1", result["test_id"], "correct", "approved", "human", "Matches requirement")
        report = export_run(self.store, "run-1")
        self.assertEqual(1, report["generation_attempts"]); self.assertEqual(1, report["human_approved"])
        exported = load_json(self.store / "outputs/agent1/runs/run-1/exports/agent2-tests.json")
        self.assertEqual("TEST-DEMO-001", exported["tests"][0]["test_id"])

    def test_invalid_response_is_preserved(self):
        req = requirement(self.ev["evidence_id"], "approved")
        class Invalid:
            def generate(self, model, prompt, schema): return "not-json", {}
        with self.assertRaises(json.JSONDecodeError): generate_candidate(self.store, req, [self.ev], Invalid(), "qwen-mock", "bad-run")
        self.assertEqual(2, len(list((self.store / "outputs/agent1/runs/bad-run/raw_responses").glob("*.json"))))

    def test_inference_cannot_approve_or_hide_missing_information(self):
        req = requirement(self.ev["evidence_id"], "approved")
        response = candidate(req, self.ev["evidence_id"])
        response["review_status"] = "approved"
        response["missing_information"] = ["Numerical tolerance needs review"]
        result = generate_candidate(self.store, req, [self.ev], MockClient(response), "mock", "guard")
        self.assertEqual("pending", result["review_status"])
        self.assertEqual("blocked_missing_information", result["execution_readiness"])
        self.assertEqual(0, export_run(self.store, "guard")["human_approved"])

if __name__ == "__main__": unittest.main()

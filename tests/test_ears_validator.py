import json
import tempfile
import unittest
from pathlib import Path

from agent1.core import Agent1Error, load_json, prompt_for, validate_schema
from agent1.ears_validator import validate_files, validate_record
from agent1.cli import main
from tests.test_agent1 import requirement


class EarsValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def draft(self, statement="AP_Math shall return zero.", pattern="ubiquitous"):
        record = requirement("a" * 64)
        record.update(proposed_ears_statement=statement, ears_pattern=pattern)
        return record

    def write(self, value):
        path = self.root / "input.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_five_patterns_and_components(self):
        examples = [
            ("AP_Math shall return zero.", "ubiquitous", None),
            ("When a sample arrives, AP_Math shall return zero.", "event_driven", "a sample arrives"),
            ("While the input is zero, AP_Math shall return zero.", "state_driven", "the input is zero"),
            ("If the input is zero, then AP_Math shall return zero.", "unwanted_behavior", "the input is zero"),
            ("Where limiting is enabled, AP_Math shall return zero.", "optional_feature", "limiting is enabled"),
        ]
        for text, pattern, clause in examples:
            with self.subTest(pattern=pattern):
                result, saved = validate_record(self.draft(text, pattern))
                self.assertTrue(result["valid"], result)
                self.assertEqual(clause, saved["trigger_or_state"])
                self.assertEqual("return zero.", saved["required_response"])
                self.assertEqual(text, saved["proposed_ears_statement"])
                validate_schema(saved, "requirement-v1.schema.json")

    def test_invalid_structures(self):
        cases = [("When , AP_Math shall return zero.", "event_driven"),
                 ("When input arrives AP_Math shall return zero.", "event_driven"),
                 ("AP_Math shall .", "ubiquitous"), ("shall return zero.", "ubiquitous"),
                 ("AP_Math returns zero.", "ubiquitous"),
                 ("When input arrives, AP_Math shall return zero.", "state_driven"),
                 ("While active, when input arrives, AP_Math shall return zero.", "state_driven"),
                 ("AP_Math shall respond and shall log.", "ubiquitous")]
        for text, pattern in cases:
            with self.subTest(text=text):
                self.assertFalse(validate_record(self.draft(text, pattern))[0]["valid"])

    def test_required_fields_and_reference(self):
        for field in ("requirement_id", "proposed_ears_statement", "ears_pattern", "source_references"):
            record = self.draft()
            del record[field]
            self.assertFalse(validate_record(record)[0]["valid"])
        record = self.draft()
        record["source_references"][0]["source"] = "   "
        self.assertFalse(validate_record(record)[0]["valid"])

    def test_ambiguity_is_reported_without_rewriting(self):
        record = self.draft("AP_Math shall respond quickly as needed.")
        report, candidate = validate_record(record)
        self.assertTrue(report["warnings"])
        self.assertEqual(record["proposed_ears_statement"], candidate["proposed_ears_statement"])

    def test_duplicate_ids_and_30_record_batch(self):
        record = self.draft()
        report = validate_files([self.write([record, record])], self.root)
        self.assertEqual(2, report["invalid_count"])
        records = []
        for i in range(30):
            r = self.draft()
            r["requirement_id"] = f"REQ-APMATH-{i:03d}"
            records.append(r)
        report = validate_files([self.write(records)], self.root)
        self.assertEqual(30, report["valid_count"])

    def test_corrected_revision_and_approved_record_preserved(self):
        canonical = self.root / "data/requirements/records/REQ-DEMO-001.json"
        canonical.parent.mkdir(parents=True)
        original = '{"review_status":"approved","review_history":["preserve"]}'
        canonical.write_text(original, encoding="utf-8")
        first = validate_files([self.write(self.draft())], self.root)
        second = validate_files([self.write(self.draft("AP_Math shall return one."))], self.root)
        self.assertNotEqual(first["results"][0]["saved"], second["results"][0]["saved"])
        self.assertTrue(Path(first["results"][0]["saved"]).exists())
        self.assertEqual(original, canonical.read_text(encoding="utf-8"))
        record = load_json(Path(second["results"][0]["saved"]))
        self.assertEqual("draft", record["review_status"])
        with self.assertRaises(Agent1Error):
            prompt_for(record, [])

    def test_reviewed_input_rejected(self):
        record = self.draft()
        record["review_status"] = "approved"
        self.assertFalse(validate_record(record)[0]["valid"])

    def test_bad_json_and_non_objects(self):
        path = self.root / "bad.json"
        path.write_text("{", encoding="utf-8")
        self.assertEqual(1, validate_files([path], self.root)["invalid_count"])
        for item in (None, [], 3, "text", {"requirement_id": []}):
            self.assertGreater(validate_files([self.write(item)], self.root)["invalid_count"], 0)

    def test_cli_exit_and_success(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--store", str(self.root), "validate-requirements", str(self.write(self.draft()))])
            with self.assertRaises(SystemExit) as error:
                main(["--store", str(self.root), "validate-requirements", str(self.write({}))])
        self.assertEqual(1, error.exception.code)


if __name__ == "__main__":
    unittest.main()

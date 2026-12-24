"""Command-line workflows for Agent 1."""
import argparse, json
from pathlib import Path
from agent0 import retrieve
from .core import (Agent1Error, atomic_json, content_revision, export_run, generate_candidate,
                   draft_requirement, load_json, review_candidate, revise_candidate, review_requirement, save_requirement, validate_evidence)
from .ollama import OllamaClient
from .ears_validator import validate_files

def emit(value): print(json.dumps(value, indent=2, ensure_ascii=True))

def main(argv=None):
    parser = argparse.ArgumentParser(description="Agent 1 requirements and candidate-test workflow")
    parser.add_argument("--store", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate-requirements"); p.add_argument("paths", type=Path, nargs="+", help="Requirement JSON objects, arrays, or directories")
    p = sub.add_parser("retrieve"); p.add_argument("query"); p.add_argument("--db", type=Path, default=Path("data/agent0.sqlite")); p.add_argument("--top-k", type=int, default=5); p.add_argument("--source-contains", default=""); p.add_argument("--category", required=True, choices=["authoritative_requirement", "design", "interface_documentation", "implementation_context", "test_context", "other"])
    p = sub.add_parser("import-requirement"); p.add_argument("path", type=Path)
    p = sub.add_parser("draft-requirement"); p.add_argument("requirement_id"); p.add_argument("--evidence", type=Path, nargs="+", required=True); p.add_argument("--statement", required=True); p.add_argument("--pattern", required=True, choices=["ubiquitous", "event_driven", "state_driven", "optional_feature", "unwanted_behavior", "combined"]); p.add_argument("--response", required=True); p.add_argument("--trigger-or-state"); p.add_argument("--condition", action="append", default=[])
    p = sub.add_parser("list-requirements"); p.add_argument("--status", choices=["draft", "approved", "rejected", "clarification_required"])
    p = sub.add_parser("show-requirement"); p.add_argument("requirement_id")
    p = sub.add_parser("review-requirement"); p.add_argument("requirement_id"); p.add_argument("decision", choices=["approved", "rejected", "clarification_required"]); p.add_argument("--reviewer", required=True); p.add_argument("--rationale", required=True); p.add_argument("--edited-statement")
    p = sub.add_parser("generate"); p.add_argument("requirement_id"); p.add_argument("--evidence", type=Path, nargs="+", required=True); p.add_argument("--model", required=True); p.add_argument("--run-id", required=True); p.add_argument("--design-context", default=""); p.add_argument("--ollama-url", default="http://127.0.0.1:11435")
    p = sub.add_parser("review-test"); p.add_argument("run_id"); p.add_argument("test_id"); p.add_argument("quality", choices=["correct", "wrong", "incomplete"]); p.add_argument("disposition", choices=["approved", "rejected", "requires_revision"]); p.add_argument("--reviewer", required=True); p.add_argument("--rationale", required=True)
    p = sub.add_parser("export"); p.add_argument("run_id")
    p = sub.add_parser("revise-test"); p.add_argument("run_id"); p.add_argument("path", type=Path); p.add_argument("--editor", required=True); p.add_argument("--rationale", required=True)
    args = parser.parse_args(argv); store = args.store.resolve()
    try:
        if args.command == "validate-requirements":
            report = validate_files(args.paths, store)
            emit(report)
            if report["invalid_count"]:
                parser.exit(1)
        elif args.command == "retrieve":
            records = retrieve(args.db, args.query, args.top_k, args.source_contains)
            for record in records:
                record["source_category"] = args.category; validate_evidence(record)
                atomic_json(store / "data/evidence" / f"{record['evidence_id']}.json", record)
            emit(records)
        elif args.command == "import-requirement":
            record = load_json(args.path)
            if record.get("revision") in (None, "AUTO"): record["revision"] = content_revision(record)
            emit({"saved": str(save_requirement(store, record)), "revision": record["revision"]})
        elif args.command == "draft-requirement":
            records = [load_json(path) for path in args.evidence]
            record = draft_requirement(args.requirement_id, args.statement, args.pattern, args.response,
                                       records, args.trigger_or_state, args.condition)
            save_requirement(store, record); emit(record)
        elif args.command == "list-requirements":
            records = [load_json(p) for p in sorted((store / "data/requirements/records").glob("*.json"))]
            emit([{"requirement_id": r["requirement_id"], "status": r["review_status"], "revision": r["revision"]} for r in records if not args.status or r["review_status"] == args.status])
        elif args.command == "show-requirement": emit(load_json(store / "data/requirements/records" / f"{args.requirement_id}.json"))
        elif args.command == "review-requirement": emit(review_requirement(store, args.requirement_id, args.decision, args.reviewer, args.rationale, args.edited_statement))
        elif args.command == "generate":
            req = load_json(store / "data/requirements/records" / f"{args.requirement_id}.json"); evidence = [load_json(p) for p in args.evidence]
            emit(generate_candidate(store, req, evidence, OllamaClient(args.ollama_url), args.model, args.run_id, args.design_context))
        elif args.command == "review-test": emit(review_candidate(store, args.run_id, args.test_id, args.quality, args.disposition, args.reviewer, args.rationale))
        elif args.command == "export": emit(export_run(store, args.run_id))
        elif args.command == "revise-test": emit(revise_candidate(store, args.run_id, load_json(args.path), args.editor, args.rationale))
    except (Agent1Error, OSError, json.JSONDecodeError) as error: parser.exit(1, f"Agent 1: {error}\n")

if __name__ == "__main__": main()

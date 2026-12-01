# DO-178C Requirements-Based Testing Research

Local evidence retrieval and human-gated candidate-test generation for DO-178C avionics software verification. Agent 0 indexes ArduPilot C/C++ flight code and provides auditable provenance. Agent 1 takes one human-approved EARS requirement and produces one structured candidate test. It does not execute tests, report coverage, or approve its own output.

## Features

- **Lexical Retrieval (BM25 via SQLite FTS5):** Exact symbol and identifier matching for C/C++ source code. Zero external pip dependencies.
- **Dense Semantic Retrieval:** Conceptual intent matching using local Ollama embeddings (`embeddinggemma:300m`).
- **Reciprocal Rank Fusion (RRF):** Fuses lexical and semantic ranking mathematically (`Score = Σ 1 / (60 + rank)`).
- **Audit Provenance:** Records include file SHA-256 digests, source locations, and revision metadata where verified.

## Architecture and research status

| Component | Responsibility | Status |
| --- | --- | --- |
| Agent 0 | Retrieve cited evidence using SQLite FTS5 and optional local embeddings | Implemented |
| Agent 1 validator | Validate five EARS patterns and persist draft revisions | Implemented and tested offline |
| Agent 1 generation | Generate candidate tests from human-approved requirements | Local Ollama integration and mocked tests |
| Human review | Approve requirements and independently review tests | Explicit workflow |
| Agent 2 | Execute approved tests and collect LLVM coverage | Future integration |

Current scope is **AP_Math only**. The local source snapshot's upstream ArduPilot revision remains unverified. Current evidence uses file SHA-256 hashes and line references. The research repository commit must not be presented as an ArduPilot revision.

The baseline contains 20 requirements, with human approval recorded for 001?018. Requirements 019?020 remain drafts. There are 32 authored candidate tests: 17 normal-range, 5 boundary, 2 robustness, and 8 complementary-condition cases. Ten contain expected values or bounds; 22 remain incomplete. All tests are pending human review and blocked by recorded source-authority or technical gaps.

This candidate run was authored from documentation through the Agent 1 workflow, without Ollama inference or target execution. Model selection remains provisional until GPU benchmarking. All inference is intended to run locally, without cloud LLM APIs. These research artifacts do not establish DO-178C certification compliance, execution success, or MC/DC coverage.

See the [requirements and design note](docs/AP_MATH_REQUIREMENTS.md), [review guide](docs/AP_MATH_TEST_REVIEW.md), and [candidate summary](outputs/agent1/runs/apmath-human-approved-20261201/summary.json).

## Usage

### 1. Build Index
```powershell
python agent0.py index
```

### 2. Lexical (BM25) Query
```powershell
# Exact symbol search
python agent0.py query "segment_intersection" --top-k 3

# Filter by source file
python agent0.py query "segment_intersection" --source-contains "vector2.cpp" --top-k 1
```

### 3. Hybrid Query (Semantic + Lexical)
```powershell
# Requires local Ollama running with embeddinggemma:300m
python agent0.py --db data/agent0-hybrid.sqlite index --model embeddinggemma:300m
python agent0.py --db data/agent0-hybrid.sqlite query "where do two finite line segments cross" --top-k 3
```

## Requirements

- Python 3.11+ (with built-in `sqlite3` and FTS5 enabled).
- Git.

## Agent 1 quickstart

```powershell
python -m pip install -r requirements.txt
python -m unittest tests.test_ears_validator tests.test_agent1
python agent0.py index
python agent1.py retrieve "segment_intersection" --source-contains vector2.cpp --category implementation_context --top-k 3
python agent1.py draft-requirement REQ-ID --evidence data\evidence\EVIDENCE_ID.json --pattern event_driven --statement "When ..., the system shall ..." --response "..."
```

Prepare a requirement JSON matching `schemas/requirement-v1.schema.json`, using `"revision": "AUTO"` on first import. A human must approve it before generation:

```powershell
python agent1.py import-requirement path\to\draft.json
python agent1.py list-requirements
python agent1.py show-requirement REQ-ID
python agent1.py review-requirement REQ-ID approved --reviewer "Human Name" --rationale "Reviewed against cited source"
python agent1.py generate REQ-ID --evidence data\evidence\EVIDENCE_ID.json --model LOCAL_MODEL_TAG --run-id local-evaluation-001
python agent1.py review-test local-evaluation-001 TEST-ID incomplete requires_revision --reviewer "Human Name" --rationale "Expected-result tolerance is unspecified"
python agent1.py export local-evaluation-001
```

Durable artifacts live under `data/requirements`, `data/evidence`, and `outputs/agent1/runs/RUN_ID`. Previous requirement revisions and invalid raw responses are retained. See `docs/OFFLINE_GPU_DEPLOYMENT.md` and `docs/MODEL_RESEARCH.md` for deployment and model-selection details.

## Offline EARS requirement validator

Validate an existing draft JSON record, a JSON array of records, or a directory of JSON files:

```powershell
python agent1.py validate-requirements data/requirements/ap_math_drafts/REQ-APMATH-001.json
python agent1.py validate-requirements data/requirements/ap_math_drafts
python -m unittest tests.test_ears_validator tests.test_agent1
```

Inputs use `schemas/requirement-v1.schema.json` and must be unreviewed drafts. The validator derives `trigger_or_state`, `conditions`, `required_response` and the content revision from the unchanged statement; those derived fields may be omitted on input. It identifies the five simple patterns by their prefixes, requires a system and one `shall` response, checks source references and schema fields, and rejects duplicate IDs within a batch. Conditional clauses require a comma; `If ..., then ... shall ...` and the project's existing `If ..., ... shall ...` form are supported. Combined patterns are outside this simple validator's scope.

The JSON result lists errors, ambiguity warnings, extracted trigger/condition/state/response and saved paths. Exit status is 1 if any record fails; valid members of a mixed batch are still saved. Ambiguity warnings are heuristic and do not establish semantic correctness, numerical testability or source authority. Correct the input and rerun the same command.

Successful records are stored in `data/requirements/validated/ID/REVISION.json`; reports are stored in `outputs/agent1/validation`. Schema status `draft` means **Pending Human Review**. Revalidation preserves earlier revisions, canonical records and review history, including approved requirements with the same ID. Staging does not make a requirement eligible for test generation or change existing approvals. For a new ID, import the validated JSON and use the existing explicit human-review command before generation. Do not import a staged draft over an approved canonical record; changes to approved requirements require a separate review decision. No LLM, network access or new dependencies are used.

## Repository layout and portability

| Path | Contents |
| --- | --- |
| `agent1/` | Validation, review, persistence, inference, and CLI |
| `schemas/` | Evidence, requirement, and test-case contracts |
| `tests/` | Offline automated tests |
| `tools/` | AP_Math draft and authored-candidate builders |
| `data/evidence/` | Supporting excerpts and integrity metadata |
| `data/requirements/` | Drafts, validated revisions, canonical records, and history |
| `outputs/agent1/` | Retained candidate runs, reports, and exports |
| `docs/` | Design notes, review guidance, and deployment instructions |

Replace example IDs, file paths, and model tags with actual local values. Requirement approval does not approve tests. Review each candidate's expected result and execution readiness before approval. Export selects tests with recorded approval; it does not establish that they are executable or correct.

Retained evidence includes original machine-local paths. On another machine, regenerate or deliberately rebind evidence against verified files and review resulting revisions. Preserve historical identities and approvals. Historical records may retain superseded provenance claims; current records explicitly flag the unverified upstream revision.

Additional source downloads, extracted distribution directories, virtual environments, databases, and model downloads are excluded from new commits. Research JSON is retained for traceability. Validation and unit tests run offline after the pinned dependencies are installed.

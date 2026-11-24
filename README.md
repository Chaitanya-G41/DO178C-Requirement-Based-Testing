# DO-178C Requirement-Based Testing: Agent 0

Local evidence retrieval and human-gated candidate-test generation for DO-178C avionics software verification. Agent 0 indexes ArduPilot C/C++ flight code and provides auditable provenance. Agent 1 takes one human-approved EARS requirement and produces one structured candidate test. It does not execute tests, report coverage, or approve its own output.

## Features

- **Lexical Retrieval (BM25 via SQLite FTS5):** Exact symbol and identifier matching for C/C++ source code. Zero external pip dependencies.
- **Dense Semantic Retrieval:** Conceptual intent matching using local Ollama embeddings (`embeddinggemma:300m`).
- **Reciprocal Rank Fusion (RRF):** Fuses lexical and semantic ranking mathematically (`Score = Σ 1 / (60 + rank)`).
- **Audit Provenance:** Every result includes file SHA-256 digests, commit hashes, and line ranges.

## Target Module

- **Module:** `libraries/AP_Math` (ArduPilot commit `321896137f54315a77b847999ed5cfbc343fd7e4`).
- **Pilot Decision:** `Vector2::segment_intersection` in `vector2.cpp` (`if ((u >= 0) && (u <= 1) && (t >= 0) && (t <= 1))`).
- **Next module:** `AP_Arming`, after the AP_Math pilot. Its revision and verification scope remain to be selected.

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
python agent0.py --db data/agent0-hybrid.sqlite query "where do two finite line segments cross" --top-k 3
```

## Requirements

- Python 3.11+ (with built-in `sqlite3` and FTS5 enabled).
- Git.

## Agent 1 quickstart

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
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
python agent1.py generate REQ-ID --evidence data\evidence\EVIDENCE_ID.json --model qwen3:30b --run-id baseline-qwen3-001
python agent1.py review-test baseline-qwen3-001 TEST-ID correct approved --reviewer "Human Name" --rationale "Expected result follows from approved requirement"
python agent1.py export baseline-qwen3-001
```

Durable artifacts live under `data/requirements`, `data/evidence`, and `outputs/agent1/runs/RUN_ID`. Previous requirement revisions and invalid raw responses are retained. See `docs/OFFLINE_GPU_DEPLOYMENT.md` and `docs/MODEL_RESEARCH.md` for deployment and model-selection details.

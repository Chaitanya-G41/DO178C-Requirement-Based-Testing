# DO-178C Requirement-Based Testing: Agent 0

Local evidence retrieval engine for DO-178C avionics software verification. Indexes ArduPilot C/C++ flight code and provides auditable, cryptographic provenance (SHA-256 digests, Git commit hashes, and 1-based line ranges) for downstream verification agents.

## Features

- **Lexical Retrieval (BM25 via SQLite FTS5):** Exact symbol and identifier matching for C/C++ source code. Zero external pip dependencies.
- **Dense Semantic Retrieval:** Conceptual intent matching using local Ollama embeddings (`embeddinggemma:300m`).
- **Reciprocal Rank Fusion (RRF):** Fuses lexical and semantic ranking mathematically (`Score = Σ 1 / (60 + rank)`).
- **Audit Provenance:** Every result includes file SHA-256 digests, commit hashes, and line ranges.

## Target Module

- **Module:** `libraries/AP_Math` (ArduPilot commit `321896137f54315a77b847999ed5cfbc343fd7e4`).
- **Pilot Decision:** `Vector2::segment_intersection` in `vector2.cpp` (`if ((u >= 0) && (u <= 1) && (t >= 0) && (t <= 1))`).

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

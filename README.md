# Agent 0 — Local Evidence Retrieval for DO-178C Verification

Agent 0 is the evidence and retrieval foundation of an AI-assisted DO-178C avionics software verification prototype. It indexes and retrieves flight code and verification artifacts with strict cryptographic and versioned provenance.

Each JSON result contains an evidence ID, excerpt, relevance score, and citation with source path, SHA-256 file digest, 1-based line ranges, and pinned Git commit hash.

## Architecture

Agent 0 provides a dual-retrieval engine:
1. **Lexical Retrieval (BM25 via SQLite FTS5):** Exact symbol and identifier matching for C/C++ source code (e.g., function names, variable tokens). Runs 100% locally with zero external pip dependencies.
2. **Dense Semantic Retrieval (EmbeddingGemma via Ollama):** Conceptual intent matching for natural language queries without requiring prior knowledge of C++ function names.
3. **Reciprocal Rank Fusion (RRF):** Fuses lexical and semantic rankings mathematically (`Score = Σ 1 / (60 + rank)`).

---

## Prerequisites

- **Python 3.11+** (with built-in `sqlite3` and FTS5 enabled).
- **Git** (for commit hash provenance).
- *(Optional for Hybrid Search)* **Ollama** running locally on `http://127.0.0.1:11434` with `embeddinggemma:300m-qat-q4_0`.

---

## Quickstart

### 1. Build the Evidence Index
Index the ArduPilot `libraries/AP_Math` codebase into SQLite:

```powershell
python agent0.py index
```

This creates the local database `data/agent0.sqlite`.

### 2. Run a Lexical (BM25) Query
Search for exact C++ functions or symbols:

```powershell
python agent0.py query "segment_intersection" --top-k 3
```

Filter by source file:
```powershell
python agent0.py query "segment_intersection" --source-contains "vector2.cpp" --top-k 1
```

---

## Hybrid Search (Lexical + Semantic)

To enable dense neural embeddings alongside BM25:

1. Start your local Ollama server with cloud telemetry disabled:
   ```powershell
   $env:OLLAMA_NO_CLOUD = '1'
   $env:OLLAMA_HOST = '127.0.0.1:11434'
   $env:OLLAMA_MODELS = Join-Path (Resolve-Path .\data\ollama) 'models'
   .\data\ollama\ollama.exe serve
   ```

2. Build the hybrid index (one-time):
   ```powershell
   python agent0.py --db data/agent0-hybrid.sqlite index --model embeddinggemma:300m-qat-q4_0
   ```

3. Query using natural language:
   ```powershell
   python agent0.py --db data/agent0-hybrid.sqlite query "where do two finite line segments cross" --top-k 3
   ```

---

## ArduPilot Target Module

The pilot module in this repository is **`libraries/AP_Math`** (pinned to ArduPilot commit `321896137f54315a77b847999ed5cfbc343fd7e4`), specifically focusing on `Vector2::segment_intersection` in `vector2.cpp` and `vector2.h`. 

This function provides:
- A compound 4-condition safety decision: `if ((u >= 0) && (u <= 1) && (t >= 0) && (t <= 1))`
- Existing upstream unit tests in `tests/test_vector2.cpp` and `tests/test_segment_intersection.cpp`.
- A bounded, self-contained mathematical scope suitable for MC/DC analysis and requirements-based test generation.

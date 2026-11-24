# Provisional Qwen shortlist for Agent 1

Research checked on 24 November 2026. This is a provisional deployment shortlist, not a benchmark result. The final model must be selected after the server GPU/VRAM inventory and a fixed, human-reviewed task comparison are available.

| Candidate | Why shortlist it | Approximate Ollama artifact | Main trade-off |
| --- | --- | --- | --- |
| `qwen3:30b` | Strong general reasoning and instruction following; MoE model activates about 3B of 30B parameters; text-only and suitable for the controlled requirement task. | 19 GB | Provisional default, but structured-output correctness must be measured locally. |
| `qwen3.5:27b` | Newer general model family with reasoning/coding improvements and a 256K advertised context. | 17–20 GB | Multimodal capacity is unnecessary here; runtime support and exact offline weight provenance must be verified. |
| `qwen3-coder:30b` | 30B/3.3B-active model with strong C/C++ and repository-oriented training. | 19 GB | Coding specialization may be less reliable than a general model for interpreting natural-language requirements. |

Use `qwen3:30b` only as the initial configuration default. Compare all feasible candidates on the same approved requirements using schema-validity rate, Correct/Wrong/Incomplete human labels, evidence-reference validity, latency, and peak VRAM. Failed generations remain in the denominator.

The Qwen team states that Qwen3 open weights use Apache 2.0 and describes 30B-A3B as a 30B-total, 3B-active MoE model. Ollama lists local artifact sizes and context windows for these candidates. Exact GGUF licenses and checksums must be retained beside transferred weights.

Primary sources:

- Qwen3 release and license/model architecture: https://qwenlm.github.io/blog/qwen3/
- Ollama Qwen3 catalog: https://ollama.com/library/qwen3
- Ollama Qwen3.5 catalog: https://ollama.com/library/qwen3.5
- Ollama Qwen3-Coder catalog: https://ollama.com/library/qwen3-coder
- Official Ollama GGUF import instructions: https://github.com/ollama/ollama/blob/main/docs/import.mdx

No claim is made here about task-specific superiority, hallucination resistance, GPU throughput, or actual memory use; those require the planned controlled benchmark on the college server.

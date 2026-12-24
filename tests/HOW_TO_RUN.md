# Verification

From the root: `python -m pytest -q tests --basetemp .pytest-run-UNIQUE-ID`. This root-level temporary directory also works on a fresh clone before `outputs/` exists. Use a new directory name to preserve previous evidence; pytest clears the selected basetemp.

Set `LLVM_BIN` to the matching toolchain bin directory to enable the real compiler integration test. Without it, that test is explicitly skipped. Use a fresh --basetemp path when preserving earlier results.

The suite checks EARS validation, evidence integrity, human review/export, revision handling, edits and rejections, real LLVM profiles/MC/DC, incorrect oracles, removed truth vectors, timeout logging, unknown LLVM layouts, source tampering, impact analysis and external report identity. Synthetic fixtures are isolated in temporary stores. A passing suite does not constitute running the college Qwen 14B benchmark, LDRA or the whole ArduPilot module.

Agent 2 hardening adds malformed MC/DC layouts, real nested/repeated/negated expressions, exclusion of error profiles from aggregate coverage, no-build behavior for fully blocked suites, rejection of unsupported stateful/extra-input cases, saved-byte inventories, escaped offline reports, current-review-aware diagnostics, review packets and the native checkout gate. Synthetic approvals in tests are fixture data only. `tests/test_experiments.py` also verifies that relocated-source edits still map to affected requirements.

`tests/test_apmath_catalogue.py` checks all draft interfaces/source projections, mixed Boolean/numeric and per-element unit policies, overflow and dimension gates, pending jerk proposals, and diagnostic comparison semantics. With `LLVM_BIN` set it also compiles the catalogue and runs all 52 engineering vectors, preserving draft status and coverage gaps rather than approving project tests.

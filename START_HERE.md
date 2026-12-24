# Reading roadmap

Read [README.md](README.md) first for fresh-clone commands and the boundary between engineering demonstrations and reviewed project execution. Generated evidence stays local: an `outputs/...` path in a guide is a local artifact location, not a file bundled with this source branch.

## 1. Understand the contracts

Read [schemas/HOW_TO_READ.md](schemas/HOW_TO_READ.md), then the requirement, test-case, module and Agent 2 suite schemas. Follow requirement/evidence IDs, source hashes, approval state, readiness and revision pins. Typed bindings connect JSON values to actual function parameters; natural-language assertions are never executed.

## 2. Follow evidence and human review

- `agent0.py`: `index`, `retrieve`, `ardupilot_revisions`.
- `agent1/ears_validator.py`: EARS parsing and structural checks; syntax validity is not technical correctness.
- `agent1/core.py`: requirement review, candidate generation, test revision/review and export.
- `agent1/ollama.py` and `tools/benchmark_agent1.py`: real local-model requests, identities, budgets, timings and retained failures.
- [Agent 1 guide](agent1/HOW_TO_RUN.md): review workflow and GPU-generation prerequisites.

An approved requirement does not automatically approve its candidate tests. A later edit, rejection or changed requirement revision must not silently reuse an old approval.

## 3. Run the synthetic LLVM reference

Use the README commands, then inspect the fixture's `manifest.json`, `results.json`, per-test process/profile files, `coverage-scoped.json`, `mcdc.json`, `traceability.json` and `report.html`.

Read [agent2/HOW_TO_RUN.md](agent2/HOW_TO_RUN.md), `agent2/core.py`, `agent2/mcdc.py` and `agent2/report.py`. Distinguish assertion success, branch coverage, MC/DC pair attribution, requirement mapping and certification evidence. Completed execution can still have open coverage obligations.

## 4. Explore the bounded AP_Math catalogue

Read [the AP_Math guide](modules/ap_math/HOW_TO_RUN.md), then:

1. `tools/prepare_apmath_catalogue.py`: exact source excerpts, source projections, draft interfaces and explicit host adaptations.
2. `modules/ap_math/catalogue_host.hpp`: adapted containers/configuration and generated includes.
3. `modules/ap_math/catalogue_runner.cpp`: typed numeric ABI, entry dispatch and observable outputs.
4. `tools/smoke_apmath_catalogue.py`: separate engineering vectors, logs, profiles, coverage and remaining gaps.

The catalogue supplies 20 draft interfaces / 17 entries. It does not fill unresolved project inputs, establish source authority or approve oracles. REQ-APMATH-012's internal velocity target is not directly observed by the final-acceleration wrapper.

## 5. Resolve real handoff blockers deliberately

`tools/check_agent2_handoff.py` diagnoses existing local Agent 1 runs and can snapshot a review packet. Recognized jerk-bound proposals remain pending and retain old blockers. Use actual human revision/review before exporting.

`tools/check_native_apmath.py` checks a supplied pinned native checkout, dependencies and source equality. It never fetches, builds or approves. [Module onboarding](modules/HOW_TO_RUN.md), [Ada](modules/ada/HOW_TO_RUN.md), [LDRA](modules/ldra/HOW_TO_RUN.md) and [deployment](deployment/HOW_TO_RUN.md) describe their separate scope and access requirements.

## 6. Check changes and reproducibility

Read [tests/HOW_TO_RUN.md](tests/HOW_TO_RUN.md) and [tools/HOW_TO_RUN.md](tools/HOW_TO_RUN.md). Preserve old evidence and use new run IDs. Audit snapshots/impact analysis are conservative dependency checks, not semantic-equivalence proofs. Preparation time is not a cross-module adaptability benchmark or human repair measurement.

For the full implementation-session history and unresolved gates, read `IMPLEMENTATION_STATUS.json`. Local-only artifact paths there are not fresh-clone deliverables.

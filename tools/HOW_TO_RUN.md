# Experiments and audit

- `python -m tools.demo_agent2 --llvm-bin PATH --run-id NEW_ID`: synthetic LLVM execution smoke test.
- `python -m tools.benchmark_agent1 --run-id NEW_ID`: real local Qwen generation, after server setup.
- `python -m tools.audit_project snapshot outputs/audit/before.json`: immutable hashes of code, schemas, bindings, requirements, evidence and AP_Math sources.
- After a controlled change, create `after.json`, then `python -m tools.audit_project impact outputs/audit/before.json outputs/audit/after.json outputs/audit/impact.json`.

Impact analysis is conservative at file/evidence level. It lists affected requirements/tests; it does not silently edit, approve or invalidate saved records. Track human repair minutes separately when evaluating adaptation cost. Real GPU generation and measured code execution have distinct run directories and provenance.

- `python -m tools.check_agent2_handoff --run-id RUN --config MODULE.json`: read-only candidate/module/export diagnostics. Optional `--output NEW.json` saves a new report without overwriting. Lists independent blockers; never approves, exports, compiles or executes tests. Passing preflight does not establish runtime correctness or coverage.
- Add `--review-packet outputs/audit/NEW_PACKET` instead of `--output` to snapshot the review inputs without changing them. Use the real review workflow after a human resolves the listed issues; packet copies are not approvals.
- `python -m tools.check_native_apmath data/ardupilot-full --expected-commit FULL_SHA`: native checkout gate, including source-byte equality, required dependencies and Git/submodule state. Optional `--output NEW.json` preserves a new report. It never fetches or builds and returns nonzero when blocked.
- `python -m tools.prepare_apmath_catalogue --output outputs/adapters/NEW_ID`: all 20 AP_Math draft interfaces, exact excerpt graph and explicit host substitutions; never approves contracts.
- `python -m tools.smoke_apmath_catalogue --config CONFIG --llvm-bin PATH --run-id NEW_ID`: engineering-only vectors over all 17 entries. Preserve profiles, results, gaps and scope limitations separately from the operational project suite.
- `python -m tools.audit_project handoff BEFORE_DIAGNOSTICS AFTER_DIAGNOSTICS NEW_REPORT`: compare diagnostic issue counts on the same candidate IDs. Missing binding reduction is not requirement coverage, a human review metric or an AP_Arming generalization experiment.

Review packets can contain pending structured jerk-metric proposals, generated only for the two recognized existing authored predicate forms. They retain original blockers/metadata and do not evaluate prose, change originals or constitute approval.

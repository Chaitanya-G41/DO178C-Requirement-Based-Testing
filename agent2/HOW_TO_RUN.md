# Agent 2 in one minute

Run from the repository root with Python 3.11 and `pip install -r requirements.txt`.

1. `python agent2.py --llvm-bin PATH_TO_LLVM_BIN doctor`
2. `python -m tools.demo_agent2 --llvm-bin PATH_TO_LLVM_BIN --run-id boolean-01`
3. For reviewed project tests: `python agent2.py --llvm-bin PATH_TO_LLVM_BIN run outputs/agent1/runs/RUN/exports/agent2-tests.json --config modules/YOUR_MODULE.json --run-id UNIQUE_ID`

Outputs are under `outputs/agent2/runs/UNIQUE_ID`: manifest, build log, per-test process logs/profiles/coverage, assertions, merged LLVM report and traceability/gaps. Existing runs are never overwritten. Non-passing runs exit nonzero.

Open `report.html` for the offline human-readable view; `summary.json` is its machine-readable counterpart. `manifest.status: completed` describes execution, while `coverage_status` separately reports remaining/unavailable coverage obligations. Zero observed MC/DC records is not proof of completeness. Error executions retain diagnostic profiles but do not contribute to aggregate coverage. Stateful setup/transition assertions and unmatched/extra inputs are rejected by the stateless ABI rather than silently ignored. When all tests are blocked, no compiler build is invoked.

`python agent2.py verify UNIQUE_ID` checks the saved `artifacts.json` inventory without rerunning. For a synthetic store use `python agent2.py --store outputs/fixtures/FIXTURE_ID verify FIXTURE_ID`. The check detects modified/missing/untracked saved files; it is not a signed attestation or certification claim. Legacy runs without an inventory remain historical evidence and are not rewritten.

The four Boolean demo tests are synthetic workflow fixtures, not approvals of the 36 AP_Math candidates. Reviewed module configs supply source hashes, argument bindings and comparator policies. A test must be approved, ready, current, concrete and supported by available unchanged evidence. Missing bindings are blocked. Commands use argument arrays, no shell or evaluation of natural-language assertions.

Raw LLVM condition/MC/DC records are retained. The tested LLVM JSON layout 3.1.0 is decoded into `mcdc.json`, with condition flags and attributed test pairs reconciled using observed short-circuit vectors. Unknown formats, unmapped conditions and unproven independence pairs remain explicit gaps. Tool totals alone do not prove requirement coverage.

`coverage.json` is the unchanged LLVM binary export. `coverage-scoped.json` contains only the exact physical files in reviewed `coverage_sources` (defaults to compilation sources); raw binary totals are removed from that subset. Header/template measurements must select their physical included file. LLVM may ignore positional source filters in JSON export, so Agent 2 checks scope itself. `source_mappings` map extracted lines to original files only after exact excerpt verification. `#line` does not change physical coverage locations.

Decision mappings include `requirement_revisions`, keyed by requirement ID. Missing pins are reported as unversioned and changed pins as stale. Both remain gaps. Custom build binaries must be written inside `{run}` so an old executable cannot masquerade as a new build. Non-finite JSON numbers are rejected.

## Current handoff checkpoint (24 December 2026)

Read-only diagnostics (no approvals, exports or builds):

```powershell
python -m tools.check_agent2_handoff --run-id apmath-approved-20261202 --config outputs/adapters/ap_math-baseline-20261224-01/module.draft.json
```

Optional `--output outputs/audit/NEW-ID.json` saves a report exclusively; an existing file is never overwritten. The checker lists independent source, requirement, evidence, binding, oracle and review blockers even when a candidate is pending. `preflight_passed` is not an execution or coverage claim, and exported copies still undergo executor validation.

Saved findings: `outputs/audit/agent2-handoff-20261224-01.json`. All 36 original candidates remain blocked. The distance adapter supplies bindings for three candidates; the other 33 need additional bindings, not just approval. The distance config is deliberately draft. Its proposed specialization/domain/tolerances and upstream authority need human disposition. The empty project export is not a valid executable suite; diagnostics report this instead of changing it.

Fresh synthetic baseline: `outputs/fixtures/llvm-baseline-20261224-01/outputs/agent2/runs/llvm-baseline-20261224-01/`. Four tests passed, and the mapped target decision has all three independence pairs. Two additional harness branch/mapping gaps remain visible in `traceability.json`; `status: completed` means execution completed, not that all coverage obligations closed. Tool versions match at 23.1.7.

Next gates, in order:

1. Preserve evidence identity after relocation: the generated `data/source-map.json` maps four old source paths to hash-matching current files. Do not rewrite original citations or approved requirements.
2. Human review of the first distance test set: source authority, finite float specialization, units, numerical comparison policy and the explicit Vector2 substitute. Resolve through Agent 1 revisions/reviews, not direct JSON approval edits.
3. Review the module config independently, then export current approved/ready tests and execute them with a fresh run ID. Keep bounded-slice claims separate from full native AP_Math.
4. Validate MC/DC interpretation against LLVM's displayed records and add short-circuit/repeated-condition regression cases before extending the analyzer.
5. Complete a pinned native build; broaden requirements/bindings and review each remaining coverage gap. Only then start the AP_Arming adaptation comparison. Never invent an oracle or erase a domain gap to reach 100%.

## Review and native-build handoff

`python -m tools.check_agent2_handoff --run-id RUN --config MODULE.json --review-packet outputs/audit/NEW_PACKET` creates a new immutable-by-convention input snapshot directory with `review-queue.json`, diagnostics, candidates, requirements, evidence and a hash inventory. It creates no approval. A packet already exists at `outputs/audit/agent2-review-packet-20261224-01/` (74 input snapshots). The checker honors current matching Agent 1 reviewed copies and later rejection/edit invalidation.

`python -m tools.check_native_apmath data/ardupilot-full --expected-commit FULL_40_CHARACTER_SHA --output outputs/audit/NEW_NATIVE_CHECK.json` checks a supplied local checkout's commit, clean state, initialized submodule inventory, required paths and all 65 original AP_Math C/C++ source/header files. This command is read-only and exits nonzero when blocked. It does not download sources, approve a new revision or prove buildability. If source differs, re-baseline requirements/evidence through review instead of bypassing the gate. The saved missing-checkout result is `outputs/audit/agent2-native-readiness-20261224-01.json`.

The hardened implementation also validates malformed LLVM record structures and exercises nested, repeated and negated conditions against real LLVM. The current compatible-pair attribution is masking-aware, not a blanket unique-cause proof for arbitrary expressions. Raw LLVM and per-test vectors remain the reference evidence.

## Catalogue extension (25 December)

The full draft interface catalogue is described in `modules/ap_math/HOW_TO_RUN.md`. New config: `outputs/adapters/ap_math-catalogue-20261225-03/module.draft.json`. It has all 20 requirement bindings / 17 executable entries with typed scalar/vector/Boolean contracts. Wrong vector sizes, numeric Boolean substitutions and numeric overflow are blocked before execution. Comparator `fields` support exact Boolean flags alongside approximate vector components; `elements` support separate mixed-unit vector tolerances. No input is silently converted between physical units.

Handoff diagnostics: `outputs/audit/apmath-catalogue-handoff-20261225-02.json`. The earlier 33 binding findings are resolved at the **draft interface** level; all 36 project candidates remain blocked and the project export remains empty. Missing values, prose predicates, source authority and reviews are not bypassed.

Engineering-only report: `outputs/smoke/apmath-catalogue-20261225-02/report.html`. It explicitly distinguishes engineering hints from reviewed requirement mappings. Test execution success does not close its 81 reported structural/mapping gaps.

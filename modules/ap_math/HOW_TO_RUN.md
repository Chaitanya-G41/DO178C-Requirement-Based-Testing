# AP_Math host adapter

`python -m tools.prepare_apmath_slice` creates `outputs/adapters/ap_math/` once: exact local distance template, source-line mapping, dependency adapter, C ABI bridge, JSON runner and a **draft** module config.

Review the float specialization, finite input domain, comparison tolerances and dependency substitute. The Vector2 host adapter replaces a dependency; this is a bounded function-slice test, not a complete ArduPilot build. The original source digest is retained; upstream revision remains unresolved.

Resolve candidate blockers using reviewed design evidence, save revised candidate inputs, then use Agent 1's human test-review/export commands. Set the reviewed module config to approved with reviewer/rationale and pass it to `agent2.py run`. The three existing REQ-APMATH-001 vectors map to origin/destination and numeric result. Other functions need explicit adapters; unsupported bindings are blocked.

For full-module testing, obtain the complete pinned dependency tree and replace the bounded adapter with a native ArduPilot build. `tools/run_ap_math_mcdc.sh` separately measures the upstream segment-intersection test; it is not a run of the generated test suite.

Before building a supplied full checkout, use `python -m tools.check_native_apmath data/ardupilot-full --expected-commit FULL_SHA`. It checks all 65 baseline C/C++ source/header files rather than assuming that a few matching files identify the complete module. Missing dependencies, changed bytes or uninitialized submodules remain blockers. A matching source preflight still requires native build verification and independent harness/test review.

Quality follow-up: `python -m tools.smoke_kinematic --llvm-bin LLVM_BIN --run-id NEW_ID` compiles the exact scalar `kinematic_limit` and its math helpers from the local source. Eleven geometric/zero-limit vectors are engineering smoke cases. It retains per-test profiles, a scoped report, exact original-source projections, MC/DC pairs and gaps. Negative dir_xy is outside the documented input domain; the omitted independence case remains a gap requiring human disposition. No project test approvals are implied.

Distance smoke: `python -m tools.smoke_apmath --llvm-bin LLVM_BIN --run-id NEW_ID`. The measured file is the extracted template include, with original-header provenance. `#line` is diagnostic only. To generate a fresh versioned distance adapter without overwriting the earlier one: `python -m tools.prepare_apmath_slice --output outputs/adapters/ap_math-v2`.

## All-requirement draft ABI catalogue (25 December)

`python -m tools.prepare_apmath_catalogue --output outputs/adapters/NEW_CATALOGUE` extracts exact function/helper bodies and produces a **draft** `module.draft.json` plus `abi-contracts.json`. It supplies 20 requirement bindings / 17 distinct entries: distance, bearings, both WGS84 conversions, latitude/longitude checks, scalar/vector acceleration shaping, velocity shaping, angular shaping, acceleration limiting, square-root controller, vector kinematic limit and roll/pitch conversion.

The latest prepared version is `outputs/adapters/ap_math-catalogue-20261225-03/`. Containers/accessors, host build specialization and internal-error handling are explicitly adapted in `catalogue_host.hpp`; this is NOT a full native build. Selected Vector2 mathematical methods are copied unchanged. Original files, exact excerpt projections, hashes and GPL license text remain available. All tolerances and interface choices require review. Preparation time in `abi-contracts.json` measures local extraction/configuration only, not cross-module adaptation or human effort.

Run engineering vectors without changing project approvals:

```powershell
python -m tools.smoke_apmath_catalogue --config outputs/adapters/ap_math-catalogue-20261225-03/module.draft.json --llvm-bin data/toolchains/llvm-mingw-20261202-ucrt-x86_64/bin --run-id NEW_ENGINEERING_ID
```

Fresh evidence: `outputs/smoke/apmath-catalogue-20261225-02/`. It contains 52/52 passing engineering vectors, per-vector profiles, raw/scoped coverage, original-source projections, MC/DC attribution, `report.html`, and a saved-byte inventory. All 17 entries are exercised, not all 20 requirements independently verified. The run observes 8 compound decisions / 22 conditions, of which 6 are covered; 81 structural/mapping gaps remain explicit. No decision-to-project-requirement mapping was automatically approved.

Important contract reviews:

- Latitude/longitude entries select float degrees, not int32 E7 overloads. Bearing axis/reference and coincident-position behavior still need intended-design review.
- Geodetic LLH uses radians/radians/metres; inverse conversion has per-element angular/height tolerance proposals. Invalid Earth-center inputs and broader geodetic domain are not established by simple engineering axis cases.
- Jerk shaping exposes `accel_after` and a host-observed `accel_delta_norm`; a structured `upper_bound` assertion can express the original jerk-bound predicate without evaluating prose.
- Acceleration limiting returns a mixed object: approximate numeric components and an exact Boolean modification flag.
- Angular shaping only returns final angular acceleration. REQ-APMATH-012 concerns an internal velocity target that is not directly observed by this API; it needs a reviewed observability/design decision, not an invented output.
- Finite input/typed ABI checks are not approval of every mathematically finite operational input. Host `postype_t=float`, double-function enablement and altered internal-error logging are not target-firmware equivalence claims.

Use `tools.check_agent2_handoff` with this catalogue to inspect existing candidates. The new catalogue removes the old 33 missing-binding findings, but it does not fill placeholder inputs or approve prose oracles. Review packet: `outputs/audit/apmath-catalogue-review-20261225-01/`, with four **pending** jerk-metric proposals retaining every old blocker. Apply a proposal through `agent1.py revise-test` only after human review; use ordinary review/export afterward.

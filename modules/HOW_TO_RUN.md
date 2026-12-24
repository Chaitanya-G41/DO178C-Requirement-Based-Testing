# New modules and adaptation

`python -m tools.onboard_module NAME path/to/harness.cpp --output modules/NAME.draft.json`

This creates a hash-pinned **draft** contract. Add dependencies to source_hashes, configure input order/comparators, and obtain review. Include a JSON-output runner; never treat arbitrary generated execution prose as a shell command. `agent2.py run` uses the same validator/executor for every module; only reviewed bindings and build configuration vary.

Native build systems can use optional `build_commands` (arrays of argv arrays) and `binary`. Supported substitutions are `{root}`, `{run}`, `{clang++}`. Agent 2 logs each command, supplies LLVM instrumentation environment flags, and requires actual raw profiles. No shell expansion is performed. Check the build transcript to confirm your native build honored those flags. The binary must remain inside the project. Add build scripts and dependency headers to source_hashes, not only translation units.

Custom binaries must now be placed inside the fresh `{run}` directory. Set `coverage_sources` explicitly when measuring headers or separating product code from the harness; each measured file needs a source hash. Raw LLVM JSON and the derived scoped JSON are retained separately. An empty/missing scope fails instead of reporting success for the harness alone.

For AP_Arming, select one documented check with controllable state/dependencies before adding a whole flight stack. No AP_Arming run is claimed until that source, requirements and harness exist. Use `tools.audit_project` before/after snapshots to measure change impact and track human adaptation time. The current generic host runner supports finite scalar/vector inputs and exact/approximate/upper-bound outputs; stateful sequences need their own reviewed harness entry point.

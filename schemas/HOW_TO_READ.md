# JSON contracts

- `requirement-v1`: proposed/approved EARS, source/evidence IDs, review history, revision.
- `test-case-v1`: test intent, concrete inputs, expected outputs, readiness and review state.
- `agent2-suite-v1`: exported test collection; each test is also checked against test-case-v1.
- `module-v1`: reviewed source hashes, executable entry names, input order, tolerances and optional decision mappings.

Agent 2 results are saved with explicit statuses: passed, failed, blocked, error. Manifests identify input/config/source/binary hashes and compiler versions. Raw LLVM exports retain LLVM's own schema/version; unknown MC/DC layouts remain unverified. `mcdc.json` maps per-test vectors to stable source-hash/span decision IDs. Traceability keeps unresolved mappings visible. Review fields are local audit records, not cryptographic identities.

Optional `module-v1.bindings.*.input_contracts` declare scalar/vector/Boolean shape, vector length and float32/float64/int32/Boolean storage type. These are reviewed ABI declarations, not inferred operational limits or automatic unit conversion. When present, they must cover every bound input; runtime checks reject contradictory/overflowing values.

Comparator policies can use recursive `fields` for exact object keys with separate policies (e.g. approximate acceleration plus exact modification flag), or `elements` for exact array length with per-position policies (e.g. LLH radians/radians/metres). They do not evaluate Python or natural-language predicates. Old homogeneous `exact`, `approx` and `upper_bound` policies remain supported.

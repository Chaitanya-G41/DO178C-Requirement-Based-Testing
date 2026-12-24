# LDRA comparison boundary

Institutional installation, entitlement and actual report export are required. No LDRA results are fabricated here.

Normalize an actual report to `schemas/external-coverage-v1.schema.json`: exact tool/version, MC/DC variant, source and suite hashes, raw report hash, reviewer/rationale, source spans and condition outcomes with raw evidence references. This is an analyst-reviewed interchange contract, not a guessed LDRA proprietary format.

`python -m tools.import_external_coverage import ACTUAL_REPORT NORMALIZED.json outputs/external/NEW_IMPORT`

`python -m tools.import_external_coverage compare LLVM_NORMALIZED.json LDRA_NORMALIZED.json outputs/external/comparison.json`

Comparison requires the same source, tests and MC/DC interpretation and reports obligation-level disagreements. Preserve build/target differences when interpreting results. Real vendor execution remains dependent on institutional access.

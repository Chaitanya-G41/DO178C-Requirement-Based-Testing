# DO-178C Requirements-Based Testing Research

Local, human-gated research pipeline for evidence retrieval, EARS requirements, test generation and Clang/LLVM execution/MC/DC analysis. This is a prototype, not a qualified certification tool or an operational avionics deployment.

| Component | Responsibility |
| --- | --- |
| Agent 0 | Retrieve source/document evidence with hashes and citations; never invent an upstream revision |
| Agent 1 | Validate EARS, generate candidate tests through local Ollama, retain raw responses and record human review |
| Agent 2 | Validate reviewed/current tests, build/run a harness, check outputs, collect LLVM evidence and report unresolved gaps |

Start with [the reading and execution roadmap](START_HERE.md). Component guides live inside `agent1/`, `agent2/`, `modules/`, `schemas/`, `tools/`, `deployment/` and `tests/`.

## Fresh-clone engineering demonstration

Use Python 3.11+ and install the Python dependencies:

```text
python -m pip install -r requirements.txt
```

Install a platform-native matching `clang++`, `llvm-profdata` and `llvm-cov` toolchain with MC/DC support. The local reference used LLVM 23.1.7; those executables and model weights are not committed. Replace `LLVM_BIN` below with the actual bin directory; this is a placeholder, not an environment-variable expansion.

```text
python agent2.py --llvm-bin LLVM_BIN doctor
python -m tools.demo_agent2 --llvm-bin LLVM_BIN --run-id boolean-01
python agent2.py --store outputs/fixtures/boolean-01 verify boolean-01
python -m tools.prepare_apmath_catalogue --output outputs/adapters/catalogue-01
python -m tools.smoke_apmath_catalogue --config outputs/adapters/catalogue-01/module.draft.json --llvm-bin LLVM_BIN --run-id catalogue-01
```

Open `outputs/smoke/catalogue-01/report.html`. Runs require fresh IDs and never overwrite earlier evidence. Synthetic/engineering demonstrations do not require project approvals and do not create any. The catalogue config remains draft.

For actual project tests, review the requirement, input domain, oracle, tolerance and module binding first; then use Agent 1's revision/review/export workflow before `agent2.py run`. Unresolved or stale cases remain blocked. Do not manually mark data approved just to obtain a runnable suite.

## Verification

Without LLVM, Python tests run with compiler integration explicitly skipped:

```text
python -m pytest -q tests --basetemp .pytest-run-UNIQUE-ID
```

Enable the real integration tests by setting `LLVM_BIN` to the absolute matching-toolchain bin directory before running pytest. On PowerShell:

```powershell
$env:LLVM_BIN = 'C:\path\to\llvm\bin'
python -m pytest -q tests --basetemp .pytest-run-NEW-UNIQUE-ID
```

On Linux/macOS use `LLVM_BIN=/absolute/llvm/bin python -m pytest ...`. Never reuse `--basetemp` for evidence you want to retain: pytest clears that directory.

## What has and has not been demonstrated

- The implementation-session run recorded 77 passing regression tests with real LLVM enabled and 52 passing engineering vectors across 17 draft AP_Math entries covering 20 requirement interfaces. Publication verification is recorded separately in `verification/publication.json`.
- Passing tests are not closed coverage. That catalogue run retained 81 structural/mapping gaps; only 6 of its 22 observed compound-decision conditions were covered. Scope is selected exact source excerpts/helpers, not the entire AP_Math module.
- Host containers, floating-point specializations and internal-error handling are explicit adaptations. Upstream source authority remains unresolved. The complete native ArduPilot build is not supplied or claimed.
- Internal angular velocity target observability, human test/contract review, the college Qwen benchmark, AP_Arming/stateful onboarding, Ada source coverage and actual LDRA execution remain open. The Ada/C ABI smoke does not establish Ada coverage.

`IMPLEMENTATION_STATUS.json` preserves local-session measurements and remaining gates. Referenced `outputs/`, approvals/evidence records, PDFs, toolchains and ZIPs are deliberately not committed; a fresh clone does not inherit those local approvals or run results. Generate new engineering evidence with the commands above. Historical docs under `docs/` are context, not authoritative current approval records.

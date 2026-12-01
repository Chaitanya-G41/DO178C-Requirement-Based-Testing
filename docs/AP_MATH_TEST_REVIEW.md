# AP_Math approval and candidate-test review

On 2026-12-01, the user explicitly stated: “i have reviewed first 18 requirements and i approve them”. That decision is recorded for REQ-APMATH-001 through REQ-APMATH-018 in `data/requirements/records`, with reviewer attribution, rationale, timestamp, content revision and prior draft history. REQ-APMATH-019 and 020 remain drafts. The files in `data/requirements/ap_math_drafts` preserve draft inputs; the records directory is the authoritative review state. No requirement statement was changed as part of this approval.

## How to approve a requirement

Read its statement, source excerpt, evidence and unresolved information. Resolve ambiguities in a reviewed revision before relying on them for execution. From the project root, import a new draft once, then record your decision:

```powershell
python agent1.py import-requirement data/requirements/ap_math_drafts/REQ-APMATH-019.json
python agent1.py show-requirement REQ-APMATH-019
python agent1.py review-requirement REQ-APMATH-019 approved --reviewer CHAITANYA --rationale "Reviewed the statement, interface and supporting evidence"
```

These commands are an example for a future human decision; requirement 019 has not been approved. Use `clarification_required` instead of `approved` if unresolved behavior prevents approval. Do not re-import a draft over an approved record. Approval records a human decision; it does not remove unresolved information or approve generated tests.

## Saved output

Run: `outputs/agent1/runs/apmath-human-approved-20261201`.

- `candidate-suite.json`: all 32 schema-valid candidate records.
- `candidates/`: one JSON file per test, all `review_status: pending`.
- `inputs/` and `evidence/`: exact approved input revisions and supporting header evidence.
- `raw_responses/`: authored inputs to the existing Agent 1 persistence/validation workflow.
- `summary.json`: requirement mappings, category counts and per-test blockers.
- `exports/agent2-tests.json`: empty, because no test has human approval.

Generation used documentation-grounded authored specifications through the Agent 1 workflow. No Ollama/GPU inference was run. Generation metadata explicitly identifies this method. Reproduce the specifications with `python -m tools.generate_ap_math_candidates --run-id NEW_UNIQUE_RUN_ID`; attempt IDs and timing metadata naturally differ between runs. Existing run directories cannot be overwritten by that script.

| Candidate category | Count |
| --- | ---: |
| Normal range | 17 |
| Boundary | 5 |
| Robustness | 2 |
| Other: absent trigger, disabled option or outside region | 8 |
| Total | 32 |

All 18 approved requirements have candidate mappings. Ten candidates have a specified expected value or bound. Twenty-two have null expected values, explicit missing information, and incomplete inputs where necessary. Those are retained evaluation candidates, not executable tests. No negative complementary response is inferred from a conditional requirement. All candidates remain blocked pending source-authority confirmation and applicable technical clarifications.

## Technical clarification register

| Requirement | Information needed for executable tests |
| --- | --- |
| All | Verify upstream revision and authority of local comments; approve harness bindings and comparisons. The earlier reported Git hash belongs to this research project, not ArduPilot. Evidence now uses a null upstream revision and local SHA-256 hashes. |
| 001 | Float specialization, finite input domain and tolerance. Euclidean distance supports the three selected mathematical oracles. |
| 002–003 | Bearing axes, sense, wrapping, coincidence policy and tolerance. |
| 004–005 | Coordinate units, axis convention, WGS84 parameters, singularities and tolerance. |
| 006–007 | Latitude/longitude ranges, endpoint inclusion and overload scaling. A function that is not invoked has no return to assert. |
| 008–009 | Units, domain, tolerance and exact progress/overshoot policy. Current candidates assert only the documented jerk bound. |
| 010–011 | Whether total limits constrain an internal target or the returned jerk-shaped acceleration; initial acceleration outside the bounds; disabled behavior. |
| 012 | Angular velocity is an internal intermediate, not an exposed output; approve an observable oracle and min/max conventions. |
| 013 | Target versus returned acceleration limits, zero-disable behavior, initial state and disabled configuration. |
| 014 | General “within” versus exact saturation semantics; equality response and tolerance. Concrete exceeded-limit case uses the documented direction-preserving zero-reference behavior. |
| 015 | Exact braking/cross-track allocation and tolerance. |
| 016–017 | Region threshold, equality ownership, response law and dt handling. Do not reconstruct the law from implementation. |
| 018 | Zero-direction return is explicit and supplies two exact-zero oracles; source authority remains unresolved. |

## Human test review

- Confirm the linked approved requirement revision and evidence match the intended baseline.
- Resolve every missing input, expected result and comparison policy; keep incomplete candidates for evaluation.
- Check that each expected result follows from approved requirements/design, including any mathematical calculation.
- Confirm category and condition coverage without inventing absent-trigger, disabled or out-of-region behavior.
- Confirm Agent 2 harness bindings, output observability and platform configuration before marking readiness.
- Review each candidate separately. Use the existing `review-test` workflow with quality `correct`, `wrong` or `incomplete`, and disposition `approved`, `rejected` or `requires_revision`. Do not approve the current blocked suite for execution.

The seven Agent 1 unit tests pass, including preservation of invalid responses and enforcement of pending status even when inference supplies approved status. JSON validation establishes format compatibility only. No AP_Math test execution, LLVM coverage, MC/DC result or certification claim is made.

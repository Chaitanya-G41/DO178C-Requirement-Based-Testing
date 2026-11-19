# DO-178C Verification Prototype Implementation Plan

Build a local proof of concept that takes a reviewed requirement through test generation, execution against **one ArduPilot module**, and structural coverage reporting. The pilot covers **Agents 0–2** and produces research prototype evidence for requirements-based verification and traceability.

## 1. Scope and responsibilities

| Component | Owner | First implementation |
| --- | --- | --- |
| Agent 0 — Evidence and retrieval | Shared | Index approved local requirements, design notes, module documentation and source, and relevant DO-178C reference material. Return excerpts with document/page or commit/file/line provenance. |
| Agent 1 — Requirements and test generation | Person A | Draft EARS requirements with design context, generate one candidate per requirement using Ollama, validate its schema, and record human review. |
| Agent 2 — Analysis, execution and traceability | Person B | Extract decisions and conditions, implement the local test harness, collect coverage, and report gaps with requirement and test links. |
| Shared decisions | Lead, Person A and Person B | Agree on the pilot module and JSON schemas, select the coverage reference after a hand-checked trial, and review a sample of requirements and tests. |

Run the components as a fixed sequence of local scripts with JSON artifacts between them. The first implementation ends with a gap report and traceability matrix. Gap-driven regeneration and mutation testing belong to the broader research roadmap.

## 2. Local setup and module selection

**GPU access is available.** Before selecting an Ollama model, record the GPU model, available VRAM, system RAM and Ollama version. Compare locally runnable candidates on the same small requirement set. Record schema validity, reviewer-rated correctness, latency and memory use before choosing a model and quantization.

All inference, embeddings, document processing, indexing, build, execution and reporting run locally. Use Ollama for inference and embeddings, store models and artifacts locally, and use local compiler and coverage tools. The pipeline uses zero cloud LLM APIs or hosted processing services.

In Week 1, screen possible ArduPilot modules on four criteria before choosing one:

| Criterion | Evidence to record |
| --- | --- |
| Documentation | Module documentation, comments or design material that establish observable expected behavior. |
| Source structure | A bounded C/C++ slice with identifiable interfaces and decisions, and manageable dependencies. |
| Buildability | A pinned ArduPilot commit and a repeatable local build for the selected test configuration. |
| Testability | An existing test entry point or a feasible host-side harness with controllable inputs, observable outputs and coverage instrumentation. |

Record the selected module, commit, functions in scope, build command and smoke-test result. Complete the end-to-end pilot within that module. Use a standalone Boolean fixture to verify the coverage method before applying it to ArduPilot.

## 3. Shared contracts and pipeline

Freeze three JSON schemas in Week 1.

| Record | Required fields |
| --- | --- |
| Requirement | Requirement ID, EARS pattern, statement, trigger or state and conditions as applicable, expected response, design reference and linked source function. |
| Test case | Test ID, requirement ID, preconditions, concrete inputs, expected output, test type and review status. |
| Coverage gap | Decision ID, source location, condition ID, linked requirement or unresolved mapping, missing independence evidence, observed test IDs and explanation. |

1. **Author and review requirements.** Use documentation, comments and intended behavior first, then inspect the implementation to link source functions and record discrepancies. Include a short design note describing interfaces, inputs, outputs and state. Start with a thin slice and aim for 15–20 reviewed requirements if the selected module supports that many distinct, documented behaviors.
2. **Retrieve evidence with Agent 0.** Index the selected material locally and check that a sample query returns relevant excerpts with stable references. Supply requirement and design excerpts to Agent 1 for baseline generation. Agent 2 can retrieve code and design references for mapping.
3. **Generate with Agent 1.** Use a prompt template per EARS pattern and generate one candidate test per requirement from the requirement and design notes. Preserve raw and validated outputs, retrieved references, prompt, model version and settings. Have Person A rate candidates Correct, Wrong or Incomplete, including whether the expected result follows from the reviewed requirement. Report counts and rate on all candidates and pass reviewed, executable cases to the harness.
4. **Execute and analyze with Agent 2.** Parse the selected C/C++ slice with the build configuration and export stable decision and condition IDs. Map validated test inputs to the harness, compare observed and expected outputs, and save per-test results and raw coverage. Record tool versions, flags, source revision and unresolved mappings.
5. **Report traceability.** Link requirement ↔ test ↔ execution result and requirement ↔ function/decision ↔ coverage evidence or gap. Support lookup in either direction using stable IDs. Deterministic execution and analysis supply the measured evidence.

## 4. MC/DC method and worked example

For the decision `(A && B) || C`, use four vectors to demonstrate unique-cause independence. Each designated pair changes one supplied Boolean value and changes the decision outcome while holding the other supplied values fixed.

| Test | A | B | C | Decision |
| --- | --- | --- | --- | --- |
| T1 | 1 | 1 | 0 | 1 |
| T2 | 0 | 1 | 0 | 0 |
| T3 | 1 | 0 | 0 | 0 |
| T4 | 0 | 1 | 1 | 1 |

| Condition | Independence pair |
| --- | --- |
| A | T1 and T2 |
| B | T1 and T3 |
| C | T2 and T4 |

In the C/C++ run, record which operands short-circuit. For example, B has a fixed supplied value in T2 and T4 but is skipped during evaluation in both. Keep supplied values and observed evaluations distinct when reconciling tool output with the hand-checked pairs.

Report statement and branch or decision coverage with the metric names emitted by the selected tool. Record MC/DC separately by decision and condition. Confirm the installed compiler and coverage tool versions on the toy fixture, document the supported MC/DC variant, and reconcile pair-level or equivalent condition-independence evidence with the hand calculation. Report unsupported or unresolved obligations as **unverified** and report missing evidence as a gap. Branch counts alone are insufficient to establish MC/DC.

## 5. Tomorrow’s progress demo — 19 November 2026

Show the two tracks with small fixtures and label the evidence actually collected.

- **Local environment.** Show the GPU and memory inventory, Ollama version and locally available model, plus the compiler and coverage tool versions that have been verified.
- **Requirements to JSON.** Show one or two draft EARS requirements from a toy fixture and draft requirement, test and gap schemas. If a local model runs successfully, show one Ollama-generated candidate, schema validation and the human review result.
- **Coverage method.** Show the four Boolean vectors and their hand-checked independence pairs. If the local harness builds, run all four and show recorded outcomes and whatever coverage the installed tool emits. Label a hand calculation, observed results and tool-reported coverage by their evidence type.
- **ArduPilot readiness.** Show the shortlist and selection criteria, with build and test feasibility results where available. Mark any incomplete runs or selection checks as pending.

## 6. Two-to-three-week target

| Window | Milestone |
| --- | --- |
| Week 1 | Inventory local hardware, compare Ollama candidates, select and pin one ArduPilot module after a local smoke test, and freeze shared schemas. Start the reviewed requirement set, Agent 0 retrieval, and toy coverage validation. |
| Week 2 | Generate and review baseline candidates, extract decisions from the selected slice, and integrate the harness. Target the first traced requirement-to-execution run on the selected module. |
| Week 3 | Complete and replay the pilot run, report measured coverage and gaps, and package the traceability matrix, review results, reproducibility instructions and demo notes. |

The target is met when one pinned module has a reproducible local run from reviewed requirements and retrieved evidence through Ollama-generated candidates to execution on actual module code. The bundle must contain a baseline candidate and review status for each pilot requirement, disposition for rejected or blocked cases, execution results for accepted runnable tests, raw coverage, a per-decision MC/DC evidence or gap report, and a bidirectional traceability matrix. Report the observed review rate and coverage without requiring a preset percentage or full MC/DC for the proof of concept.

## 7. Risks and project artifacts

- **Incorrect expected outputs.** Review requirements and expected results against the design evidence before execution. Record ambiguity and discrepancies explicitly.
- **Unstable model output.** Validate JSON, keep failed candidates visible in the baseline, and preserve the prompt and model configuration.
- **Build and instrumentation limits.** Check the selected module’s build and harness before committing to it. Record the tested configuration, harness stubs and tool limitations with the results.
- **Incomplete condition evidence.** Retain raw reports and the hand-checked fixture so reviewers can reproduce the interpretation of coverage.

Store JSON schemas, requirements and design notes, agent scripts, test fixtures, review logs, coverage artifacts and demo notes in the project repo. The README should document local model setup, the pinned source revision and commands to replay the pilot.

## 8. Project references

- [Proposed architecture for the DO-178C verification system](../%5B21-10%5Dmultiagent_do178c_proposal.pdf)
- [Requirements-based testing role assignment](../%5BDO178C%5D%20Req%20based%20Testing%20-%20Draft%20Assignment%20-roles.pdf)
- [DO-178C domain understanding notes](../%5B21-10%5DDO-178C_Domain_Understanding.pdf)

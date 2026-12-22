# CACER Simulator: Audit Reporting Standards

**Phase A, Step 2 | Scientific and Functional Audit**

## 1. Purpose

Standardize audit evidence and outputs so independent section audits are comparable, reviewable, and reusable during subsequent decluttering, debugging, and testing. This document defines **how to record findings**, not which checks to perform (`audit-checklist.md`) or who approves decisions (`audit-governance.md`).

Write all audit artifacts in **English**, including scientific explanations, headings, and identifiers introduced in reports. Preserve original Italian code identifiers when quoting source evidence; record proposed translations in the intervention plan rather than silently rewriting quotations.

## 2. Reporting principles

- **One evolving artifact per purpose.** Update existing reports rather than generating a new report for every audit step. Do not duplicate the same inventory, equation, or finding across documents; cross-reference its ID.
- **Evidence before conclusions.** Cite relative source paths, function/class symbols, relevant lines where practical, and the analyzed Git revision. Do not present static reachability as runtime execution.
- **Explain scientific meaning.** Document equations in LaTeX with physical interpretation, variables, units, indices, assumptions, intermediate transformations, and the corresponding Python functions. Avoid line-by-line syntax commentary for ordinary utilities.
- **Distinguish three perspectives.** Record intended requirements, implemented calculations, and independently verified behavior separately. Never infer intended behavior solely from existing code.
- **Be concise but complete.** Summarize routine details; provide depth for critical scientific operations, unresolved interfaces, and consequential findings.
- **Preserve uncertainty.** Do not invent data provenance, scientific origins, run results, or missing requirements. Flag missing evidence and its impact.

## 3. Audit identity and check status

Every artifact begins with a compact header:

| Field | Required value |
|---|---|
| Section / scope | Approved section ID or `CENTRAL` and included functionality |
| Audit step(s) | Steps covered by the artifact |
| Owner / reviewer | Responsible researcher and scientific owner, if different |
| Source baseline | Git commit and relevant local changes, if any |
| Environment | Python/dependency reference and configuration or dataset IDs when relevant |
| Artifact status | Draft, reviewed, or approved by a named human |
| Last updated | Date and relevant decision reference |

For each checklist check, record **PASS**, **ISSUE**, **OPEN**, or **N/A** with a brief evidence reference or justification. `ISSUE` means a confirmed problem; suspected anomalies remain `OPEN` until substantiated. An `OPEN` check specifies missing evidence, potential impact, owner, and whether it blocks a conclusion or intervention.

**Three separate statuses apply:** **check status** (`PASS`, `ISSUE`, `OPEN`, `N/A`) records an individual control; **artifact status** (`draft`, `reviewed`, `approved`) records document review; **audit-gate status** (`COMPLETE`, `CONDITIONALLY COMPLETE`, `INCOMPLETE`) records readiness at the relevant step or overall scope. Artifact approval means the document accurately represents available evidence; it does not validate every model, close `OPEN` findings, or authorize interventions. A verified finding and a human-approved intervention are separate decisions.

## 4. Evidence and reproducibility

Use these evidence labels:

| Label | Meaning | Minimum citation |
|---|---|---|
| `CODE` | Direct source observation | Relative path, symbol, relevant lines, Git revision |
| `RUNTIME` | Observed execution | Entry point/command, configuration, inputs, output/log, revision |
| `TEST` | Independent check or reference calculation | Test ID, independent expected result, observed result, tolerance, run evidence |
| `REFERENCE` | Scientific or technical source | Identifiable citation and relevant formulation or claim |
| `REQUIREMENT` | Human-confirmed intended behavior | Requirement/decision ID, approver, date |
| `INFERENCE` | Interpretation not yet independently confirmed | Supporting evidence and the uncertainty to resolve |

Apply full evidence verification to consequential scientific, functional, integration, and removal findings. For routine descriptive observations, a concise source path and symbol are sufficient; do not expand analysis merely to produce exhaustive citations.

For scientific sources, distinguish **documented origin** (cited by the project), **verified theoretical correspondence** (formulation independently compared), and **potential reference** (relevant but not established as the origin).

For executed diagnostics, record command or entry point, working environment, configuration, input dataset/fixture, random seed if applicable, expected and observed results, tolerance where applicable, and location of the actual log/output. Use **not run** or **blocked** when appropriate. Never invent a test log or imply execution from code inspection.

Before classifying a defect as confirmed, record the decisive evidence, the independent basis for expected behavior, and the most plausible alternative explanation checked. If that alternative remains unresolved and could change the conclusion, retain `OPEN` status.

## 5. Stable identifiers and cross-references

Use stable IDs throughout the audit, for example:

- `LOAD-M01`: scientific model or significant model mapping.
- `LOAD-F01`: finding or uncertainty.
- `LOAD-D01`: proposed decluttering action.
- `LOAD-B01`: proposed debugging or English-standardization action.
- `LOAD-T01`: proposed or executed verification test.
- `INT-01`: cross-section interface or issue.

IDs are examples; use consistent section prefixes approved in the repository map. Do not renumber published IDs. Relationships are **many-to-many**: one finding can lead to several actions, and one test can verify several findings or actions. Linked IDs need not share a numeric suffix. Cross-section issues must link affected section IDs. Link every action to its originating finding or requirement and every test to the behavior it verifies.

## 6. Section-level artifacts

Store four core Markdown artifacts under `audit/<section-id>/`. The filenames below are recommended defaults; use a consistent convention across sections. **Authoritative ownership:** `functional-map.md` owns function inventories, execution and data flows; `scientific-models.md` owns equations, assumptions, and input provenance; `verification-findings.md` owns verification evidence and issue status; `intervention-plan.md` owns proposed actions and acceptance criteria. Other artifacts link to these records instead of copying them.

### 6.1 `functional-map.md` (Steps 2–3)

Include:
1. Section purpose, approved boundaries, and required operating modes.
2. Entry points, execution sequence, relevant internal/inter-module call graphs, and static versus runtime-confirmed paths.
3. Main input/output data flows, upstream/downstream dependencies, and interface contract references.
4. Function inventory focused on execution relevance, including alternative/legacy paths and unresolved reachability.
5. Decluttering Candidate Register: location, evidence, `REMOVE` / `PRESERVE` / `INVESTIGATE`, dependencies, risks, and prerequisites.

Prefer a concise call table or Mermaid diagram when a graph improves understanding. Do not create exhaustive diagrams for trivial modules.

### 6.2 `scientific-models.md` (Steps 4–5)

For each relevant scientific model, include:
1. Model ID, purpose, intended behavior, contributing Python functions.
2. Implemented equations in LaTeX with physical explanations, variables, units, indices, and intermediate calculations.
3. **Implementation walkthrough:** explain how contributing functions work together to implement the model, from input transformations through intermediate calculations to outputs. Focus on scientific and computational logic, not line-by-line Python syntax.
4. Equation-to-code mapping with precise symbols and function references.
5. Explicit, inferred, and unresolved assumptions; constraints, numerical methods, and applicability limits.
6. Intended-versus-implemented-versus-reference comparison, including classification of discrepancies.
7. Scientific references with provenance classification.
8. **Input Data Register:** original source where traceable, repository file/service, units, resolution, coverage, transformations from original data to consumed model input, missing-data treatment, and suitability.
9. **Step-5 model-quality assessment:** evidence-supported strengths, weaknesses, applicability limits, and areas for later improvement. Distinguish accepted scientific requirements from implementation defects and route improvements to later verification, findings, or intervention artifacts rather than implementing them during the audit.

For sections without scientific equations, state `N/A` and document their data or orchestration semantics instead. Do not manufacture a mathematical model.

### 6.3 `verification-findings.md` (Steps 6–7)

Include:
1. Verification Register: calculation/function, method, independent expected behavior, input conditions, tolerance, observed result if executed, evidence, and check status.
2. Issue Register with stable finding IDs and classifications.
3. Unresolved questions and blocking/non-blocking impact.
4. Cross-section issues requiring coordinator review.
5. Proposed systematic tests deferred to the later Testing phase.

**Minimum finding record:**

| Field | Content |
|---|---|
| ID / status | Stable ID; confirmed, suspected, limitation, or missing information |
| Location / scope | File, symbol, model, affected scenarios |
| Expected / observed | Independent requirement or reference; actual behavior and triggering conditions |
| Evidence | Source/run/test citations and alternative explanation checked |
| Impact | Scientific/functional consequence, severity, downstream dependencies |
| Next action | Verify, correct, preserve limitation, or defer; missing evidence if open |

### 6.4 `intervention-plan.md` (Step 8)

Organize recommendations into **Decluttering**, **Debugging and English Standardization**, and **Testing** backlogs. Each actionable entry includes:

- Linked finding/requirement ID and proposed action/test ID.
- Current versus expected behavior and affected files/functions.
- Specific recommendation, rationale, and priority.
- Acceptance criteria and verification method, including expected result/tolerance where applicable.
- Dependencies, risks, owner or decision needed, and approval status.

Record legacy Italian identifiers, comments, docstrings, logging/error messages, and mixed-language documentation as English-standardization candidates. Preserve original source names in evidence; flag import/API/configuration/serialization compatibility risks. Do not classify translation alone as a scientific bug or combine it with unrelated fixes.

Recommendations are **not approved code changes**. Keep approval status explicit.

## 7. Centralized artifacts

Store common outputs under `audit/` and consolidated results under `audit/consolidated/`:

- **Repository Functional Map and Audit Assignments (Step 1):** sections, file ownership, shared infrastructure, orchestration, profiles, criticality, exclusions, and baseline revision.
- **Preliminary Interface Contracts (Step 1):** producer, consumer, physical quantity, units, time conventions, data structure, and unresolved fields.
- **Interface Consistency Matrix (Step 9):** verified producer/consumer semantics, evidence, discrepancies, owners, and integration test requirements.
- **Consolidated Audit Report (Step 10):** section status summary, scientific model inventory, deduplicated findings, cross-section issues, prioritized decluttering/debugging/testing plans, blocking uncertainties, and human approval decisions.

Centralized reports should **link to section artifacts**, not reproduce their full contents.

## 8. Step handoff and exit-gate report

At the end of each requested step, provide a short chat summary and update the relevant artifact with:

- Completed step, section, and analyzed revision.
- Key results and decisive evidence links.
- Checklist checks completed, `OPEN` items, and their impact.
- Required output locations and whether they were actually saved.
- Proposed exit-gate status: **COMPLETE** (required analysis complete, no blocking uncertainty), **CONDITIONALLY COMPLETE** (deliverables complete but specified conclusions or interventions blocked), or **INCOMPLETE** (essential analysis or deliverables missing). State supporting evidence and affected decisions.
- Human decision required and **recommended** next step, not an automatically authorized step. Copilot proposes the gate status; the responsible human confirms it.

Do not claim that an artifact was saved, a test ran, or a gate was approved unless that action is supported by actual evidence or an explicit human decision. If saving is unavailable, provide the content in chat and mark file delivery as pending.

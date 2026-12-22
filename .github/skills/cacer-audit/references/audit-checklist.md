# CACER Simulator: Operational Audit Checklist

**Phase A, Step 2 | Scientific and Functional Audit**
**Purpose:** Reconstruct and assess the simulator's scientific and computational behavior, and prepare evidence-based guidance for subsequent decluttering, debugging, and testing. **This audit is diagnostic; do not modify simulator source code.**

## How to use this checklist

- **Stage A (Step 1):** Centrally coordinated repository decomposition and baseline definition.
- **Stage B (Steps 2–8):** Independent audits of assigned functional sections, with early escalation of cross-section findings.
- **Stage C (Steps 9–10):** Centrally coordinated interface review and overall audit approval, supported by section owners.
- Apply each check when relevant to the section's profile (scientific model, data processing, orchestration, reporting, shared infrastructure) and scientific criticality. Mark inapplicable checks **N/A** with a reason; do not invent mathematical models for utility-only sections.
- Record check outcomes as **PASS** (supported), **ISSUE** (confirmed defect), **OPEN** (insufficient evidence), or **N/A** (justified). A suspected anomaly is **OPEN**, not **ISSUE**, until confirmed.
- Record the analyzed Git commit and, for executed diagnostics, the command, environment, configuration, inputs, seed if applicable, expected result, and observed result. Do not report a test as executed without run evidence.
- Use precise source references and distinguish **CODE**, **RUNTIME**, **TEST**, **REFERENCE**, **REQUIREMENT**, and **INFERENCE** evidence. Before confirming a defect, check the most plausible alternative explanation, such as upstream transformations, alternate configuration, guard conditions, or intentional assumptions.
- A check is complete only when its outcome, supporting evidence, and limitations are recorded. For every **OPEN** check, specify the missing evidence, potential impact, and whether it blocks a conclusion or intervention. Distinguish **check completion**, **verified finding**, and **human-approved intervention**. **Technical completion does not constitute human scientific approval.**
- Keep the detailed coordination rules in `audit-governance.md` and artifact schemas in `reporting-standards.md`; the checks and exit gates below are authoritative for the audit activities.

---

# Stage A: Centralized preparation

## 1. Repository Decomposition and Audit Scope

**Owner:** Audit coordinator.
**Objective:** Establish coherent functional sections, shared responsibilities, a common baseline, and preliminary interface contracts.

### Checks

**Inventory and boundaries**

- [ ] Identify packages, Python modules, entry points, scripts, configurations, datasets, tests, and existing documentation.
- [ ] Map principal execution stages and dependencies at repository level.
- [ ] Group files and functions into functional sections; distinguish section-specific code, shared infrastructure, and orchestration.
- [ ] Assign ownership, including shared components, and define included/excluded functionality for each section.
- [ ] Assign a section profile and scientific criticality (**high**, **medium**, **low**) based on potential downstream impact, not code size.
- [ ] Identify alternative operating modes and features included in the intended baseline.

**Preliminary contracts and baseline**

- [ ] Identify principal producer-consumer interfaces; record quantities, expected units, temporal conventions, data structures, and known unknowns.
- [ ] Record reference Git commit, relevant dependencies/environment, representative configurations, input datasets, and available baseline outputs.
- [ ] Assign researchers and identify interfaces requiring joint review.

**Required outputs:** Repository Functional Map; Audit Assignments; Preliminary Interface Contracts; Reference Baseline.

**Exit gate:** Components and shared responsibilities are accounted for; section scopes, baseline modes, and preliminary contracts are agreed upon. Boundaries remain revisable when evidence warrants it.

---

# Stage B: Independent section audits

## 2. Execution and Data Flow Reconstruction

**Owner:** Assigned section researcher.
**Objective:** Explain how the section is invoked, which paths run, and where its data originate and go.

### Checks

**Execution**

- [ ] Trace from relevant simulator entry points to section entry functions and downstream consumers.
- [ ] Map principal internal call sequence, callers, callees, and configuration-dependent branches.
- [ ] Build a useful internal/inter-module call graph; distinguish potential static edges from runtime-confirmed paths.
- [ ] Identify alternative implementations, provider selection, callbacks, and dynamic dispatch where present.
- [ ] Identify loops, repeated/timestep execution, and unresolved reachability when relevant.

**Data**

- [ ] Trace main inputs to upstream producers and main outputs to downstream consumers.
- [ ] Record data structures, transformations, units and time conventions as known; maintain one evolving Input Data Register.
- [ ] Identify shared-state mutations where applicable.
- [ ] Compare observed exchanges with preliminary interface contracts and flag discrepancies promptly.

**Required output:** Functional Map, including call/data flows, operating modes, and unresolved paths.

**Exit gate:** Main in-scope paths and exchanges are traceable; unresolved dynamic behavior and interface questions are explicit.

## 3. Obsolete and Non-Essential Code Identification

**Objective:** Identify candidates for later removal or suspension, without deleting code.

### Checks

- [ ] Identify apparently unused functions, classes, scripts, imports, parameters, and intermediate results.
- [ ] Check potential dynamic, test, external, and alternate-mode references before declaring a component unused.
- [ ] Identify legacy/superseded implementations and multiple implementations of the same function; assess whether they are scientifically equivalent.
- [ ] Identify optional, experimental, incomplete, or out-of-baseline features and confirm baseline relevance with the responsible researcher.
- [ ] Identify removal dependencies, risks, and checks needed to protect required behavior.
- [ ] Classify each candidate **REMOVE** (sufficient evidence and outside required functionality), **PRESERVE** (required or meaningful alternative), or **INVESTIGATE** (uncertain usage or impact).

**Required output:** Decluttering Candidate Register with locations, evidence, classification, dependencies, proposed action, and verification prerequisites.

**Exit gate:** Candidates have evidence-based recommendations. No removal is authorized by the audit; absence of direct callers alone is insufficient.

## 4. Scientific and Mathematical Model Reconstruction

**Objective:** Document what the code actually calculates and compare it with intended scientific behavior and traceable theory.

### Checks

**Independent implementation reconstruction**

- [ ] Identify scientific calculations and all contributing functions, including preprocessing and intermediate calculations.
- [ ] Reconstruct implemented equations in Markdown; define variables, parameters, indices, units, constraints, and relevant time conventions.
- [ ] Identify numerical methods, initial/boundary conditions, stochastic formulations, approximations, and explicit or inferred assumptions where applicable.
- [ ] Map equations and mathematical symbols to actual Python functions, variables, and operations.
- [ ] Explain the physical meaning of each relationship, the purpose of intermediate calculations, and how contributing functions collectively implement the model.

**Requirements and references**

- [ ] Review existing requirements and ask the researcher targeted questions about intended quantities, inputs, outputs, assumptions, and operating conditions.
- [ ] Record researcher-confirmed requirements separately from code observations; do not let expectations overwrite the independent code reconstruction.
- [ ] Classify theoretical sources as **documented origin** (cited by the project), **verified theoretical correspondence** (formulation checked against a source), or **potential reference** (relevant but not established as the origin). Never present a potential reference as historical provenance.
- [ ] Compare **intended**, **implemented**, and **reference** formulations, recording differences without automatically declaring them defects.

**Required output:** Scientific Model Specification with equations, assumptions, provenance of theoretical claims, and equation-to-function mapping.

**Exit gate:** Relevant scientific operations are documented and code-traceable; significant ambiguities are resolved or recorded; researcher reviews the reconstruction.

## 5. Scientific Model and Input Data Assessment

**Objective:** Assess whether modelling choices and input data are appropriate for the intended application, separately from coding correctness.

### Checks

**Scientific adequacy**

- [ ] Evaluate physical meaning, dimensional consistency, assumptions, simplifications, applicability, and relevant numerical choices.
- [ ] Provide an explicit model-quality assessment covering evidence-supported strengths, weaknesses, applicability limits, and areas for later improvement; link improvement areas to verification, findings, or intervention planning without implementing them.
- [ ] Compare with available scientific/technical references and approved requirements; distinguish justified simplifications, unsupported choices, confirmed discrepancies, and open questions.
- [ ] Identify limitations and scenarios where the model may not be valid.

**Input provenance and suitability**

- [ ] Enrich the existing Input Data Register with original provider/source where traceable, repository path or service, physical quantity, units, resolution, coverage, and preprocessing.
- [ ] Trace scientifically relevant quantities from original data through loading and preprocessing to the values consumed by the model; record unit/time changes, missing-data handling, and potential information loss.
- [ ] Distinguish the repository location of a dataset from its original provenance.
- [ ] Assess data quality, missing values, representativeness, and consistency with model assumptions where relevant.
- [ ] Flag unknown provenance or incompatible input assumptions rather than filling gaps by inference.

**Required output:** Updated Scientific Model Specification and Input Data Register, with adequacy conclusions, explicit model strengths and weaknesses, applicability limits, and evidence-linked areas for later improvement.

**Exit gate:** Scientific suitability and input provenance have been assessed to the extent evidence allows; consequential uncertainties are classified.

## 6. Implementation and Functional Verification

**Objective:** Check whether Python operations implement the accepted formulation and whether principal execution paths behave as expected.

### Checks

**Implementation and data handling**

- [ ] Compare code operations with reconstructed equations, including units, signs, indices, timestep factors, aggregation, and constraints where relevant.
- [ ] Examine input parsing, preprocessing, missing values, output meaning, and temporal alignment where relevant.
- [ ] Examine principal paths and required alternative modes for runtime failures, silent errors, shared-state effects, and stochastic reproducibility where applicable.
- [ ] Flag discrepancies at upstream/downstream boundaries for centralized review.

**Independent diagnostics**

- [ ] For each critical calculation, specify the quantity, input conditions, independent expected result or physical invariant, verification method, and justified numerical tolerance where applicable (e.g., energy balance, state evolution, complete-hour aggregation).
- [ ] Run only targeted diagnostics needed to confirm or reject a suspected defect; use isolated outputs and preserve run evidence.
- [ ] Record expected versus observed results, tolerances, triggering conditions, and relevant alternative explanations.
- [ ] Define systematic, boundary, integration, and regression tests for the later Testing phase rather than implementing a full suite during the audit.

**Required output:** Verification Register, with checked behavior, evidence, findings, uncertainties, and proposed tests.

**Exit gate:** Critical calculations and principal paths have been examined; suspected defects are confirmed, disproved, or explicitly pending further evidence. Full regression coverage is not an audit prerequisite.

## 7. Issue Identification and Classification

**Objective:** Consolidate findings into a traceable, evidence-based register.

### Checks

- [ ] Assign stable IDs; identify affected section, file, function, model, and relevant interfaces.
- [ ] Record expected behavior and its independent source, observed behavior, triggering conditions, impact, and decisive evidence.
- [ ] Verify decisive source references against the analyzed revision and test the most plausible alternative explanation before confirming a defect.
- [ ] Distinguish **confirmed defect**, **suspected anomaly**, **known limitation**, and **missing information**.
- [ ] Classify issues as scientific/mathematical, numerical, functional, data, integration, legacy/obsolete, or documentation/language consistency.
- [ ] Assign severity and note confidence, dependencies, verification gaps, and possible downstream effects.
- [ ] Merge duplicates and flag cross-section findings for the coordinator immediately.

**Required output:** Issue Register within the Verification and Findings Register; use evidence labels CODE, RUNTIME, TEST, REFERENCE, REQUIREMENT, or INFERENCE.

**Exit gate:** Significant findings are traceable and appropriately classified; unverified claims are not presented as confirmed defects.

## 8. Intervention Planning

**Objective:** Convert findings into executable guidance for subsequent Decluttering, Debugging, and Testing phases, without implementing changes.

### Checks

**Decluttering**

- [ ] Recommend removal, preservation, suspension, or further investigation; document dependencies, risks, and required post-change checks.

**Debugging and English standardization**

- [ ] Identify confirmed scientific and functional corrections; define the intended corrected behavior.
- [ ] Identify legacy Italian identifiers (variables, functions, classes, parameters), comments, docstrings, logging, warnings, errors, and mixed-language code/documentation for translation into technically accurate English.
- [ ] Flag references affected by renaming, including imports, public APIs, configuration keys, serialized fields, external callers, and tests.
- [ ] Keep language-only changes distinct from scientific bug fixes where practical; preserve computational meaning and behavior during translation.
- [ ] Treat language inconsistencies as repository-standardization tasks, **not** automatically as functional defects.

**Testing and actionability**

- [ ] Define independent mathematical, data-processing, boundary, integration, regression, and stochastic tests where applicable.
- [ ] For every proposed action, specify **finding ID, current behavior, expected behavior, affected code, recommended action, acceptance criteria, verification method, dependencies, and risks**.
- [ ] Assign linked intervention and test IDs, priorities, and unresolved decisions; do not label candidates as approved unless a human has approved them.

**Required output:** Intervention Plan with Decluttering Backlog, Debugging and Language Standardization Backlog, and Testing Plan.

**Exit gate:** Recommendations are actionable, evidence-linked, and testable; no code change is authorized by completing the audit.

---

# Stage C: Centralized consolidation

## 9. Cross-Section Interface Review

**Owner:** Audit coordinator; producer and consumer section owners support individual reviews.
**Objective:** Verify that independently audited sections exchange and interpret data consistently.

### Checks

- [ ] Reconcile preliminary contracts with actual producer and consumer implementations.
- [ ] Check physical meaning, units, signs, data structures, dimensions, time resolution, timestamp/calendar conventions, and missing-value semantics where applicable.
- [ ] Check consistency of scientific assumptions, duplicated transformations, shared state, and configuration across interfaces.
- [ ] Consolidate cross-section findings, assign ownership, and define integration tests and correction dependencies.
- [ ] Identify section findings invalidated by interface evidence and request targeted reassessment only.

**Required outputs:** Verified Interface Consistency Matrix; Cross-Section Issue Register; Integration Testing Requirements.

**Exit gate:** Relevant interfaces are assessed, significant inconsistencies and open questions are assigned, and affected section owners have reviewed findings.

## 10. Overall Audit Consolidation and Exit Gates

**Owner:** Audit coordinator.
**Objective:** Determine whether the audit evidence and intervention guidance are sufficient to proceed to later phases.

### Checks

- [ ] Confirm section deliverables, researcher reviews, and centralized interface assessment are complete or explicitly open.
- [ ] Verify model-to-code traceability, assessed assumptions, input provenance, and classification of significant defects.
- [ ] Consolidate and deduplicate findings and intervention/test plans; resolve conflicting recommendations and assign owners.
- [ ] Identify **blocking uncertainties** (e.g., unknown units of critical quantities, unsafe deletion dependencies, unverified consequential corrections, major interface contradictions) versus **non-blocking uncertainties** (e.g., missing historical rationale or excluded optional functionality).
- [ ] Reopen only analyses whose evidence or assumptions were invalidated by cross-section findings or repository changes.
- [ ] Record human review and approval separately from Copilot's technical completion assessment.

**Overall status:**

- **COMPLETE:** Required analyses are complete; no blocking audit uncertainty remains.
- **CONDITIONALLY COMPLETE:** Deliverables exist, but specific conclusions or interventions remain blocked by identified uncertainties.
- **INCOMPLETE:** Essential analyses or deliverables are missing.

**Required output:** Consolidated Scientific and Functional Audit Report linking the repository map, section summaries, model inventory, interface matrix, issues, decluttering/debugging backlogs, testing plan, open decisions, and overall status.

**Exit gate:** Coordinator reviews the consolidated evidence and explicitly decides which findings and interventions are ready for later phases. **Completing the audit does not authorize individual code changes.**

# CACER Simulator: Audit Governance

**Phase A, Step 2 | Scientific and Functional Audit**

## 1. Purpose and authority

This document governs coordination and decisions during the scientific and functional audit. The detailed checks, deliverables, and exit criteria are defined in `audit-checklist.md`; artifact formats and evidence conventions are defined in `reporting-standards.md`.

The audit is **diagnostic only**. It may produce documentation and isolated diagnostic evidence, but does not authorize changes to simulator source code. Approval of audit findings is distinct from approval of later decluttering, debugging, or testing interventions.

## 2. Responsibilities

| Role | Responsibilities | Decision authority |
|---|---|---|
| **Audit coordinator** | Define repository sections and shared ownership; maintain common baseline and preliminary interface contracts; coordinate cross-section issues and final consolidation. | Approve section scopes and changes to them; decide targeted reassessment; approve centralized audit gates. |
| **Section researcher** | Audit the assigned section, validate scientific interpretation, document evidence and findings, and prepare intervention recommendations. | Confirm intended scientific requirements within the assigned scope; review section findings and recommend its exit-gate status. |
| **Interface reviewers** | Producer and consumer section researchers jointly examine a shared interface under coordinator oversight. | Recommend interface conclusions; escalate conflicting interpretations to the coordinator. |
| **GitHub Copilot** | Assist with repository inspection, mathematical reconstruction, evidence checking, and documentation within the requested audit step. | No authority to approve scientific conclusions, change scope, remove code, or pass a human approval gate. |

The coordinator remains accountable for centralized activities, but may delegate technical interface checks and report preparation. Each shared component must have an explicit owner; ownership does not imply that other sections may ignore its effects.

## 3. Audit stages and authorization

### Stage A: Centralized preparation (Step 1)

The coordinator approves:
- Functional decomposition, including section-specific, shared-infrastructure, and orchestration components.
- Researcher assignments, scope exclusions, and required baseline operating modes.
- Preliminary interface contracts, with uncertain fields explicitly marked.
- Reference Git commit, environment, representative configurations, and relevant datasets.

**Gate A:** Independent section audits may begin once these assignments and baseline artifacts are available and approved. Section boundaries are provisional, not immutable.

### Stage B: Independent section audits (Steps 2–8)

Researchers may independently inspect code, trace dependencies, reconstruct models, and perform permitted targeted diagnostics within their approved scope. They do not need approval for each routine read or check.

Researchers must seek a decision when:
- A scientific requirement or modelling assumption cannot be established from available evidence.
- An alternative implementation or optional feature requires a baseline-scope decision.
- A proposed conclusion materially affects another section's requirements or interfaces.
- A necessary investigation would substantially expand the approved scope.

**Gate B:** The section researcher reviews the scientific reconstruction, significant findings, and intervention recommendations. A completed analysis with unresolved questions is not automatically approved for the interventions affected by those questions.

### Stage C: Centralized consolidation (Steps 9–10)

The coordinator organizes interface reviews with the relevant producer and consumer researchers, reconciles overlapping findings, and consolidates the intervention and testing plans.

**Gate C:** The coordinator determines overall audit status and explicitly records which findings or proposed interventions are ready for later phases. This does **not** authorize any code change.

## 4. Cross-section coordination

- Flag consequential cross-section findings **as soon as they are discovered**, rather than waiting for Step 9.
- Identify the producing and consuming sections, affected functions or data contracts, observed inconsistency, and supporting evidence.
- Notify the coordinator and relevant section owner(s); do not silently redefine another section's approved requirements.
- Where two researchers disagree about an interface, preserve both interpretations and the evidence supporting each until a decision is recorded.
- Update preliminary interface contracts only through a coordinated decision; retain the previous interpretation for traceability.

**Example:** If a load profile is produced as hourly energy in kWh but consumed as power in kW, both section owners review the interface. The coordinator records the agreed quantity and the affected findings and tests.

## 5. Changes, dependencies, and targeted invalidation

Every audit artifact must identify the analyzed Git revision and relevant configuration or dataset baseline. If the repository changes, an artifact is not automatically invalid, but evidence tied to modified code or data must be reassessed before reuse.

When a new finding, changed requirement, or repository modification may invalidate earlier work:

1. Identify the affected functions, scientific assumptions, input datasets, or interface contracts.
2. Identify prior conclusions that depend on them, including findings in other sections.
3. Record the reason for possible invalidation and notify affected owners.
4. Reopen **only the affected checks**, unless their dependencies cannot be isolated.
5. Update evidence references, status, and the reviewed revision; retain the prior decision history.

**Example:** A discovered daylight-saving-time error in shared calendar handling may require reassessment of load, PV, and energy time-series checks, not repetition of their complete audits.

Section scope changes follow the same process: the researcher proposes the revised boundary and affected responsibilities; the coordinator approves it and assigns any additional work.

## 6. Evidence and uncertainty decisions

- **Confirmed findings** require decisive evidence and a check of the most plausible alternative explanation. An inference alone does not establish a defect.
- **OPEN findings** must identify missing evidence, potential impact, responsible owner, and the conclusion or intervention they may block.
- **Blocking uncertainty:** Missing evidence could invalidate a critical scientific conclusion, an interface contract, or the safety of a proposed consequential intervention.
- **Non-blocking uncertainty:** A documented gap does not affect the current baseline or the decision being made, such as an unknown historical citation for an otherwise independently verified calculation.

The coordinator and relevant researcher decide whether an uncertainty blocks a specific gate or intervention. Avoid treating every OPEN item as a reason to halt unrelated work.

## 7. Decisions and audit handoffs

Record consequential human decisions against a section, step, finding ID, or interface ID, including:
- Decision and approver.
- Date and applicable Git revision or baseline.
- Evidence or rationale.
- Conditions, unresolved questions, and affected work.

At each stage boundary, provide a short handoff pointing to existing artifacts: approved scope and revision, completed step, decisive findings, open decisions, and the next authorized step. Do not reproduce full reports in handoffs.

A researcher or coordinator explicitly authorizes the next audit step. Copilot must not infer approval from a completed report, a passing diagnostic check, or a general request to audit the repository.

## 8. Audit versus subsequent intervention phases

- **Audit (Phase A, Step 2):** Diagnose and document. Targeted diagnostic execution is permitted when safe and needed to substantiate findings; systematic regression testing is planned for the later testing phase.
- **Decluttering (Step 3):** Execute separately approved removals or feature suspensions with defined preservation checks.
- **Debugging (Step 4):** Execute separately approved scientific and functional corrections and English standardization of legacy Italian code elements, preserving intended behavior except for authorized fixes.
- **Testing (Step 5):** Execute systematic scientific, functional, integration, and regression verification against explicit acceptance criteria.

For each later intervention, approval must identify the affected finding(s), authorized scope, expected result, and verification criteria. A passed test does not substitute for human acceptance of the change.

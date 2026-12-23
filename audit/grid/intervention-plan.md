# GRID Intervention Plan

| Field | Value |
|---|---|
| Section / scope | `GRID` - decluttering, debugging, English standardization, and testing guidance derived from the completed GRID audit |
| Audit step(s) | Step 8: Intervention Planning |
| Owner / reviewer | Giulia Giacomini; ENERGY owner, REPORT owner, and audit coordinator for cross-section items |
| Source baseline | Git commit `5720e3b551add7195116ed74a296ea5acfcf7009`; local pre-existing changes are unrelated generated Python bytecode under `files/energy/input/DSM_optimizer/__pycache__/` |
| Environment | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; pandapower 3.3.2; approved `config.yml`; example GRID workbook and generated baseline artifacts |
| Artifact status | Reviewed; Step 8 gate confirmed by responsible GRID researcher Giulia Giacomini on 2026-12-23 |
| Last updated | 2026-12-23 |

This plan is diagnostic guidance only. It does not authorize source changes,
deletions, interface decisions, or test-suite implementation. Findings and
evidence are owned by
[verification-findings.md](verification-findings.md); execution and
decluttering classifications remain in
[functional-map.md](functional-map.md); model and unit assumptions remain in
[scientific-models.md](scientific-models.md).

## 1. Intervention status and priorities

| Priority | Meaning in this plan |
|---|---|
| P0 | Resolve before accepting a dependent GRID/ENERGY interface or safety-relevant result |
| P1 | Correct before accepting the affected configured baseline behavior |
| P2 | Complete during authorized cleanup or before broad user-scenario support |
| P3 | Preserve or review when centralized ownership evidence becomes available |

Confirmed defects are actionable, but their implementation belongs to the
later debugging phase. Open interface questions require the coordinator and
the relevant producer/consumer owners before an intervention is accepted.

## 2. Decluttering backlog

No removal is approved by this plan. Each candidate requires the listed
dependency check and preservation verification.

| ID | Linked finding / requirement | Current versus expected behavior | Affected code | Recommendation and rationale | Acceptance criteria / verification | Dependencies, risks, owner, approval |
|---|---|---|---|---|---|---|
| `GRID-D01` | Functional-map candidate; no finding | A fully commented legacy solver block coexists with the active modular solver; expected retained path is the active implementation only | `src/Functions_Grid_Simulator_2.py:186-425` | Remove the commented block after checking external copy/paste or documentation dependence; it is not executable and duplicates superseded logic | No active or documented workflow depends on the block; both GRID modules import; annual baseline retains 8,760 rows and 16 result tables (`GRID-T17`) | P2; risk of losing historical reference; GRID decluttering owner; pending approval |
| `GRID-D02` | `GRID-F02`, `GRID-REQ-02`, `GRID-REQ-04` | Active initializer regenerates a companion scenario and upstream outputs; expected GRID consumes active CACER outputs once | `src/Functions_Grid_Simulator_2.py:923-1005` | Suspend/replace the companion regeneration only after the ENERGY-GRID handoff and identity contract are approved; do not delete the only current companion-baseline route prematurely | Existing exchange output is consumed without rerunning PV, LOAD, HVAC, BESS, or exchange; exact POD/timestamp/unit/sign identity passes before `runpp()` (`GRID-T11`/`GRID-T12`) | P0; risk of breaking current baseline and silently changing scenario; ENERGY/GRID/coordinator; not approved |
| `GRID-D03` | Functional-map candidate; baseline excludes branch | Uncalled voltage-regulating `gen` creation exists; expected minimum baseline does not use it | `src/Functions_Grid_Simulator_1.py:438-486` | Remove after repository/external-reference check; preserve the distinct `sgen` decision separately | Imports, network construction, notebook execution, and annual baseline remain unchanged; no `gen`-mode caller is lost (`GRID-T17`) | P2; risk to undocumented external users; GRID decluttering owner; pending approval |
| `GRID-D04` | Functional-map candidate; baseline excludes grid storage | Optional grid storage helpers are uncalled and distinct from ENERGY-owned CACER BESS; expected minimum GRID path has no grid-storage mode | `src/Functions_Grid_Simulator_1.py:520-592` | Remove after confirming no external/alternate-mode dependency; do not alter ENERGY BESS code | GRID import, configured network construction, notebook, and annual baseline pass; ENERGY BESS behavior is unchanged (`GRID-T17`) | P2; risk of conflating two storage models; GRID decluttering owner with ENERGY owner; pending approval |
| `GRID-D05` | Functional-map candidate; baseline uses configured Excel network | Exploratory IEEE/CIGRE widget is outside CACER execution; expected baseline uses configured workbook only | `src/Functions_Grid_Simulator_1.py:3,1665-1777` | Remove after checking external callers; preserve configured plotting and network construction | Wildcard imports, notebook plotting, configured network construction, and annual power flow remain available (`GRID-T17`/`GRID-T18`) | P2; risk to undocumented exploratory users; GRID decluttering owner; pending approval |
| `GRID-D06` | `GRID-F07`, `GRID-O03`/`GRID-O07` | General violation helpers are required, but current thresholds are hardcoded; expected helpers remain available and use approved scenario limits | `src/Functions_Grid_Simulator_2.py:18-81` | Preserve; route threshold correction to debugging rather than decluttering | Alternate bus/asset limits, exact boundaries, multiple violations, and corrected transformer rating produce expected reports; no regulatory claim is made (`GRID-T15`) | P1; risk of deleting required reporting; GRID + REPORT owners; preserve, correction not approved |
| `GRID-D07` | Centralized REPORT ownership | Plotting/post-processing reachability is incomplete; expected ownership and required consumers are reconciled before removal | `src/Functions_Grid_Simulator_1.py:649-1653` and notebook/report consumers | Preserve pending Steps 9–10; classify individual helpers only after REPORT and external-use review | Required notebook plotting and persisted-result consumers remain functional; no duplicate REPORT responsibility is removed prematurely (`GRID-T18`) | P3; risk of breaking user-facing outputs; coordinator/GRID/REPORT; preserve pending review |
| `GRID-D08` | Functional-map candidate; no finding | `io` and `os` imports appear unused; expected imports are minimal without changing behavior | `src/Functions_Grid_Simulator_2.py:4`; `src/Functions_Grid_Simulator_1.py:17` | Remove only as an isolated cleanup | Module imports, wildcard imports, network construction, and annual baseline pass (`GRID-T17`) | P2; low technical risk; GRID decluttering owner; pending approval |
| `GRID-D09` | `GRID-F02`, `GRID-O01`, functional-map candidate | Optional `sgen` mode is wired but not integrated into time-series result persistence; expected generation representation is single and non-double-counted | `src/Functions_Grid_Simulator_1.py:395-436`; `create_network(..., flag_gen=True)` | Investigate and obtain a decision: retain as a supported alternative with explicit contracts, or remove after proving the canonical signed exchange path is sufficient | If retained: define time series, Q semantics, double-counting prevention, and `sgen` results. If removed: signed-load generation remains correct and no external caller is lost (`GRID-T16`) | P0; risk of double-counting generation and incomplete results; coordinator/GRID/ENERGY; not approved |
| `GRID-D10` | Functional-map candidate; `GRID-O08` | Incomplete hosting-capacity wrapper expects nested results not produced by the annual solver; expected minimum baseline excludes it while preserving general reporting | `src/Functions_Grid_Simulator_2.py:84-184` | Remove only after external/dynamic-caller check; do not remove `GRID-D06` helpers | Imports, annual result production, and retained voltage/line/transformer reporting pass; no approved hosting-capacity requirement is lost (`GRID-T17`) | P2; risk to an undocumented future feature; GRID decluttering owner/coordinator; pending approval |

## 3. Debugging and English-standardization backlog

### 3.1 Functional and scientific corrections

| ID | Linked finding / requirement | Current versus expected behavior | Affected code / data | Recommended action and rationale | Acceptance criteria / verification | Dependencies, risks, owner, approval |
|---|---|---|---|---|---|---|
| `GRID-B01` | `GRID-F01`, `GRID-REQ-06` | Active solver aggregates to `"1H"`; expected `config.yml:delta_t` controls execution | `src/Functions_Grid_Simulator_2.py:879-917`; `config.yml` | Propagate the configured interval and reject unsupported values explicitly; preserve timestep energy semantics | Complete 15-minute and supported hourly runs have complete indexes, preserved energy, expected extrema, convergence, and schema (`GRID-T09`/`GRID-T10`) | P1; risk of altered runtime and result volume; GRID debugging owner; not approved |
| `GRID-B02` | `GRID-F02`, `GRID-REQ-02`–`GRID-REQ-05`, `INT-07`, `INT-12` | GRID reruns upstream models and uses a companion scenario without identity validation; expected one canonical active scenario and fail-fast mismatch | `initialize_load_flow_simulator()`; ENERGY export/GRID input boundary | Replace the orchestration only after owners approve the identity manifest/mapping and boundary contract; validate POD set, timestamps, units, signs, and scenario/configuration identity before `runpp()` | Existing outputs are consumed once; missing/extra/duplicate/mismatched PODs fail with identifiers; representative withdrawal/injection direction passes (`GRID-T11`/`GRID-T12`) | P0; risk of breaking current baseline or accepting wrong-scenario results; ENERGY/GRID/coordinator; blocked pending decision |
| `GRID-B03` | `GRID-F03`, data contract | Missing PODs only warn and joins/reindexing can return NaN; expected invalid data fails explicitly | `preprocess_profiles()` at `src/Functions_Grid_Simulator_2.py:470-518` | Add explicit validation for required columns, NaNs, duplicate/missing timestamps, annual coverage, and mapping completeness; do not convert missing data to zero | Malformed fixtures fail before power flow with actionable diagnostics; valid zero consumption remains valid (`GRID-T13`) | P1; risk of rejecting legacy inputs or changing missing-data semantics; GRID debugging owner; not approved |
| `GRID-B04` | `GRID-F04`, result contract | Failed solves leave zero rows with only a printed count; expected failure status is distinguishable from valid zero | `run_time_series_pf()` and result persistence at `src/Functions_Grid_Simulator_2.py:697-747` | Persist a failure mask/status and define how REPORT and serialized results consume it; preserve successful rows | Forced and physical non-convergence cases carry explicit status and cannot be interpreted as valid zeros (`GRID-T14`) | P1; risk of result-schema compatibility changes; GRID + REPORT owners; not approved |
| `GRID-B05` | `GRID-F05`, `GRID-O03` | Workbook/code use `630` as `sn_mva`; expected approved transformer rating is `0.63 MVA` | `files\grid\0. input_data\example_network.xlsx`; `create_trafos()` | Correct the input/unit contract through an authorized data/debugging change and validate rating units before construction | Transformer loading and thermal reports use `0.63 MVA`; baseline and alternate-rating tests pass (`GRID-T15`) | P1; risk of invalidating historical result comparisons; GRID/data owner; not approved |
| `GRID-B06` | `GRID-F07`, `GRID-O07` | Reporting hardcodes `0.95/1.05` and `>100%`; expected validated scenario limits and explicit global policy | `bus_voltage_violations_analysis()`, line/trafo helpers; network/configuration contract | Make reporting consume scenario-defined bus bounds and asset ratings; keep global margins in configuration and avoid regulatory claims | Alternate limits, exact boundaries, multiple elements, and corrected transformer rating report expected violations (`GRID-T15`) | P1; risk of changing existing reports; GRID + REPORT/coordinator; blocked pending policy confirmation |
| `GRID-B07` | `GRID-O01`, `GRID-D09` | Signed net load is accepted for balanced constant-PQ studies; optional `sgen` path risks double-counting | GRID load/generator construction and result paths | Preserve the accepted signed-load convention; if `sgen` remains, define a mutually exclusive representation and result schema | Mixed withdrawal/injection signed-load versus split `load`/`sgen` equivalence remains within approved tolerance (`GRID-T16`) | P0; risk of scientific double-counting; ENERGY/GRID owner; decision required |

### 3.2 English standardization

Language changes must be separated from scientific corrections and preserve
public names/configuration keys unless compatibility is explicitly planned.

The following register is exhaustive for the active GRID scope at revision
`5720e3b551add7195116ed74a296ea5acfcf7009`: the two GRID Python modules,
`4. Tutorial_power_flow_simulator.ipynb`, GRID-owned configuration keys, and
the text/schema of `files\grid\0. input_data\example_network.xlsx`. Searches
found no Italian user-facing GRID log, warning, or error message and no
Italian text in `files\grid\3. report\report_parameters.yml`.

| ID | Exact location / complete candidate set | Recommended treatment | Compatibility, acceptance, and dependencies |
|---|---|---|---|
| `GRID-L01` | Misspelled English identifier and comment: `preliminar_check_hc_analysis_TS()` and “preliminar check” in `src/Functions_Grid_Simulator_2.py:83-84` | Do not rename independently because `GRID-D10` proposes removal of the entire excluded hosting-capacity path. If removal is not approved, rename to `preliminary_check_hc_analysis_ts` and update every static, dynamic, notebook, and external reference | Decluttering decision `GRID-D10` comes first. If removed, verify with `GRID-T17`; if retained and renamed, verify with `GRID-T19`. Owner: GRID decluttering/language owner; pending approval |
| `GRID-L02` | Misspelled “trasformer” in `src/Functions_Grid_Simulator_1.py:169,171-172` | Correct all three comments to “transformer”; this is comment-only and must not be combined with the `0.63 MVA` scientific correction | No runtime compatibility risk; verify with `GRID-T19`. Owner: GRID language owner; not approved |
| `GRID-L03` | Italian output-format comments “si salva in formato ...” in `src/Functions_Grid_Simulator_1.py:513,587,634,645,674,1036-1037,1081,1132-1133,1180-1181,1216-1217,1382,1485,1575,1644` | Translate consistently to “save as HTML” / “save as PNG”, or remove when the adjacent call is self-explanatory | Preserve paths, formats, dimensions, and plotting behavior with `GRID-T19`; coordinate with `GRID-D03`–`GRID-D07`. Owner: GRID language owner; not approved |
| `GRID-L04` | Mixed Italian/English comments “heatmap con seaborn” and “heatmap con plotly” in `src/Functions_Grid_Simulator_1.py:1043,1061` | Translate to “heatmap with seaborn” and “heatmap with Plotly” | Comment-only; verify with `GRID-T19`. Owner: GRID language owner; not approved |
| `GRID-L05` | Serialized Italian workbook field `stato` in sheet `switch`; consumed at `src/Functions_Grid_Simulator_1.py:310`, documented in `4. Tutorial_power_flow_simulator.ipynb:145`, and quoted in the audit evidence | Prefer a documented loader alias from external `stato` to internal `closed`; rename the workbook column only through an approved schema migration with backward-compatible handling | High compatibility risk; verify legacy/migrated fixtures with `GRID-T20`. Owner: GRID/data owner and coordinator; not approved |
| `GRID-L06` | Mixed-language/user-schema text embedded in workbook sheet `categories`: column `Modelli finanziamento`; values `Individuale` and `domestico`. The same `domestico` category is shared outside GRID, including `config.yml:187` | Treat these as canonical CACER user-schema/interface fields, not local GRID renames. Translate only after centralized schema ownership review and provide an explicit value migration/map | Cross-section compatibility with GENERAL/ENERGY/FINANCE; verify with `GRID-T20`. Owner: coordinator with GENERAL/ENERGY/FINANCE/GRID owners; blocked pending decision |
| `GRID-L07` | Misspelled workbook header `disbursment` in sheet `categories` | Correct to `disbursement` only through the canonical workbook-schema migration; identify all consumers before changing the header | Cross-section compatibility risk; verify with `GRID-T20`. Owner: coordinator and registry/finance data owners; blocked pending decision |
| `GRID-L08` | Misspelled “trasformer” in `4. Tutorial_power_flow_simulator.ipynb:109,111` | Correct both explanatory sentences to “transformer” | Documentation-only; verify with `GRID-T19`. Owner: GRID documentation owner; not approved |
| `GRID-L09` | Misspelled public configuration key `forldername_graphs_PF_analysis` in `config.yml:175`, consumed at `src/Functions_Grid_Simulator_1.py:31,511,585,632,643,672,1032,1129,1177,1214,1378,1481,1571` | Migrate to `foldername_graphs_PF_analysis` with a temporary explicit compatibility path or coordinated atomic update; do not silently fall back on a missing key | Public configuration compatibility risk; verify with `GRID-T20`. Owner: GRID/configuration owner; not approved |

The English identifiers `FromBus`, `ToBus`, `From_Bus`, `To_Bus`, `Bus`,
`indexBus`, `indexLoad`, `indexFlexLoad`, and `costLoadRelaxation` are naming
style inconsistencies, not Italian-language candidates. They may be handled
by a separately approved Python naming cleanup, but are intentionally excluded
from this exhaustive language-standardization register to avoid conflating
style refactoring with the required English translation.

## 4. Testing plan

These tests are planned for the later Testing phase, not implemented by this
audit. They are linked to the existing verification IDs and acceptance
conditions.

| ID | Linked finding/action | Test scope and expected result | Priority / dependencies |
|---|---|---|---|
| `GRID-T09` | `GRID-F01` / `GRID-B01` | Complete configured 15-minute execution: 35,040 timestamps, complete result index, convergence status, preserved annual energy, extrema, and 16-table-compatible schema | P1; requires timestep correction and valid input contract |
| `GRID-T10` | `GRID-F01` / `GRID-B01` | Supported hourly regression: 8,760 complete timestamps, same unit/sign/schema checks, with differences in extrema explicitly reported | P1; paired with `GRID-T09` |
| `GRID-T11` | `GRID-F02`/`GRID-F06` / `GRID-B02` | Independent positive-withdrawal and negative-injection fixtures trace from ENERGY output through GRID conversion to external-grid direction | P0; requires ENERGY/GRID `INT-07` decision |
| `GRID-T12` | `GRID-F02` / `GRID-B02` | Missing, extra, duplicate, reordered, and mismatched POD/scenario cases fail before `runpp()`; active outputs are not regenerated | P0; requires `INT-12` identity contract |
| `GRID-T13` | `GRID-F03` / `GRID-B03` | NaN, missing/duplicate timestamp, incomplete coverage, missing/extra POD, malformed power-factor, and valid-zero cases have explicit outcomes | P1; requires data-validation policy |
| `GRID-T14` | `GRID-F04` / `GRID-B04` | Forced and physical non-convergence remain distinguishable from valid zero results through persistence and REPORT | P1; requires downstream failure-status contract |
| `GRID-T15` | `GRID-F05`/`GRID-F07` / `GRID-B05`/`GRID-B06` | Alternate bus limits, asset ratings, exact boundaries, multiple violations, and corrected `0.63 MVA` transformer produce expected reports | P1; requires scenario-limit policy and corrected data |
| `GRID-T16` | `GRID-O01` / `GRID-B07` | Balanced constant-PQ signed-load versus split load/`sgen` equivalence remains within the approved numerical tolerance | P0; requires any `sgen` mode decision |
| `GRID-T17` | `GRID-D01`/`GRID-D03`/`GRID-D04`/`GRID-D05`/`GRID-D08`/`GRID-D10`; conditional `GRID-L01` removal | Decluttering preservation: static/external reference checks pass; both GRID modules and wildcard notebook imports succeed; configured network construction and the annual baseline retain required result tables; general violation helpers remain available; ENERGY BESS behavior is unchanged | P2; run after each independently approved removal batch, not only after all removals |
| `GRID-T18` | `GRID-D05`/`GRID-D07` | Plotting/REPORT preservation: notebook-used plots, persisted-result consumers, output paths/formats, and centrally assigned REPORT responsibilities remain available after any approved plotting/helper removal | P3; requires Steps 9–10 ownership decision and representative output fixtures |
| `GRID-T19` | `GRID-L01`–`GRID-L04`, `GRID-L08` | Language-only preservation: diff review confirms no executable expression or notebook code-cell change except an approved retained-symbol rename; Python syntax/imports and notebook JSON validity pass; output paths and formats are unchanged | P2; retained public-symbol rename requires reference and compatibility-alias checks |
| `GRID-T20` | `GRID-L05`–`GRID-L07`, `GRID-L09` | Schema/configuration migration: legacy and migrated workbook/configuration fixtures produce semantically identical switch states, categories, registries, and plot destinations; missing both old and new fields raises an actionable error | P1; requires centralized schema ownership and an explicit migration/compatibility policy |

## 5. Open decisions and handoff

| Decision | Required decision-maker | Why it blocks dependent work |
|---|---|---|
| Approve the active ENERGY-GRID sign/direction trace and `INT-07` evidence | ENERGY and GRID owners, coordinator | A reversed or transformed sign can produce converged but physically wrong network results |
| Define canonical scenario/POD identity and manifest fields for `INT-12` | Coordinator with ENERGY and GRID owners | GRID cannot safely replace companion regeneration or fail mismatches without an agreed identity invariant |
| Confirm scenario-defined reporting limits and global-margin policy | GRID owner/coordinator; REPORT owner for output semantics | Generic violation reporting cannot be accepted while thresholds and asset-rating sources are duplicated or inconsistent |
| Decide whether optional `sgen` mode is supported | GRID/ENERGY owners and coordinator | Retaining it requires a complete contract; removing it requires preserving signed exchange behavior |
| Define persisted non-convergence status for REPORT | GRID and REPORT owners | A correction can change result schema and downstream interpretation |

## 6. Step 8 checklist and exit gate

| Check | Status | Evidence / limitation |
|---|---|---|
| Decluttering recommendations include dependencies, risks, and preservation checks | `PASS` | `GRID-D01`–`GRID-D10` are classified and linked to functional-map evidence; no removal is authorized |
| Debugging and English-standardization corrections are distinct and actionable | `PASS` | `GRID-B01`–`GRID-B07` separate scientific/functional work from the exhaustive, scope-bounded `GRID-L01`–`GRID-L09` language register |
| Testing plan covers mathematical, data, boundary, integration, regression, and stochastic behavior where applicable | `PASS` with `N/A` stochastic scope | `GRID-T09`–`GRID-T20` cover applicable GRID behavior; no GRID-owned stochastic calculation was identified |
| Every proposed action has finding/requirement links, acceptance criteria, verification, dependencies, risks, and owner | `PASS` | Backlog entries provide these fields; approval remains explicit and pending |
| Cross-section actions and unresolved decisions are assigned | `OPEN` | `INT-07`/`INT-12`, REPORT failure semantics, limit policy, and `sgen` scope require coordinator/owner decisions |
| No source change or intervention is authorized by the audit | `PASS` | This artifact records guidance only; implementation belongs to later approved phases |

**Step 8 gate: CONDITIONALLY COMPLETE — confirmed by responsible GRID
researcher Giulia Giacomini on 2026-12-23.**

The GRID intervention and testing guidance is complete and actionable for the
confirmed findings. The gate remains conditional because the highest-priority
actions depend on unresolved ENERGY-GRID identity/sign decisions, scenario
limit policy, optional `sgen` scope, and REPORT failure-status semantics.
Those dependencies are explicitly assigned and do not justify implementing
changes during the audit.

This confirmation records technical completion of GRID Step 8 only. It does
not authorize debugging, decluttering, testing implementation, or any
simulator source modification, and the section audit stops here.

## 7. Final integrity cross-check

| Cross-check | Status | Result |
|---|---|---|
| Every `GRID-F`, `GRID-D`, `GRID-B`, `GRID-L`, and `GRID-T` identifier is unique | `PASS` | Authoritative definitions are `GRID-F01`–`GRID-F07`, `GRID-D01`–`GRID-D10`, `GRID-B01`–`GRID-B07`, `GRID-L01`–`GRID-L09`, and `GRID-T01`–`GRID-T20`; no cross-kind collision exists. Repeated appearances elsewhere are links to the same record, not new definitions. |
| Every linked identifier exists | `PASS` | Automated scan found no undefined `GRID-F`/`D`/`B`/`L`/`T` reference. |
| Every confirmed finding has decisive evidence | `PASS` | `GRID-F01`: `GRID-T01`/`T02` plus active call evidence; `GRID-F02`: `GRID-T07`, source path, and confirmed requirements establish the orchestration discrepancy while the boundary semantics remain separately open; `GRID-F03`: `GRID-T04`; `GRID-F04`: `GRID-T05`; `GRID-F05`: `GRID-T08`, workbook/code evidence, and the confirmed 0.63 MVA requirement. `GRID-F06` is open and `GRID-F07` is a known limitation, so neither is overstated as a confirmed defect. |
| Every open finding names an owner and blocking scope | `PASS` | Section 1.1 of [verification-findings.md](verification-findings.md) assigns `GRID-F02`, `GRID-F04`, `GRID-F06`, and `GRID-F07` to the relevant GRID, ENERGY, REPORT, and coordinator roles and states exactly which acceptance decision each blocks. |
| Every intervention has acceptance criteria and a verification test | `PASS` | All 26 `GRID-D`, `GRID-B`, and `GRID-L` actions link at least one test. `GRID-T17`–`GRID-T20` were added for decluttering preservation, plotting/REPORT preservation, language-only invariance, and schema/configuration migration. |
| No proposed intervention is marked approved without an explicit human decision | `PASS` | Every intervention is marked pending, not approved, blocked pending a decision, or preserve-pending-review. No implementation approval is claimed. |
| Step 8 remains separate from debugging, decluttering, and testing | `PASS` | This plan repeatedly states that it is diagnostic guidance, that tests are planned rather than implemented, and that implementation belongs to later approved phases. |

During this cross-check, the original open-item table was corrected because
`GRID-F06` had been reused for non-convergence evidence even though its unique
issue-register meaning is the ENERGY-GRID sign boundary. The non-convergence
evidence now correctly links `GRID-F04`; `GRID-F06` retains only the sign
boundary meaning.

### Automated identifier/action validation

Command, run from the repository root:

```powershell
@'
import re
from pathlib import Path
root = Path(r'audit\grid')
functional = (root / 'functional-map.md').read_text(encoding='utf-8')
verification = (root / 'verification-findings.md').read_text(encoding='utf-8')
intervention = (root / 'intervention-plan.md').read_text(encoding='utf-8')
scientific = (root / 'scientific-models.md').read_text(encoding='utf-8')

def table_ids(text, prefix):
    return re.findall(rf'^\|[ \t]*`GRID-({prefix}\d+)`', text, re.M)

issue_section = verification.split('## 3. Issue register', 1)[1].split('## 4.', 1)[0]
definitions = {
    'F': {'GRID-' + value for value in table_ids(issue_section, 'F')},
    'D': {'GRID-' + value for value in table_ids(functional.split('## 9. Step 3 Decluttering Candidate Register', 1)[1].split('### Step 3 reachability', 1)[0], 'D')},
    'B': {'GRID-' + value for value in table_ids(intervention, 'B')},
    'L': {'GRID-' + value for value in table_ids(intervention, 'L')},
    'T': ({'GRID-' + value for value in table_ids(verification, 'T')} |
          {'GRID-' + value for value in table_ids(intervention, 'T')}),
}
expected = {
    'F': {f'GRID-F{i:02d}' for i in range(1, 8)},
    'D': {f'GRID-D{i:02d}' for i in range(1, 11)},
    'B': {f'GRID-B{i:02d}' for i in range(1, 8)},
    'L': {f'GRID-L{i:02d}' for i in range(1, 10)},
    'T': {f'GRID-T{i:02d}' for i in range(1, 21)},
}
all_definitions = set().union(*definitions.values())
all_text = '\n'.join((functional, scientific, verification, intervention))
references = set(re.findall(r'GRID-[FDBLT]\d+', all_text))

for kind in 'FDBLT':
    print(f'{kind}_ids=', ','.join(sorted(definitions[kind])))
    print(f'{kind}_missing_or_extra=', sorted(definitions[kind] ^ expected[kind]))
print('cross_kind_collisions=', len(all_definitions) - sum(map(len, definitions.values())))
print('undefined_references=', sorted(references - all_definitions))

intervention_rows = [line for line in intervention.splitlines() if re.match(r'^\| `GRID-[DBL]\d+`', line)]
missing_tests = [re.search(r'GRID-[DBL]\d+', line).group() for line in intervention_rows if not re.search(r'GRID-T\d+', line)]
approval_markers = ('not approved', 'pending approval', 'blocked pending', 'decision required', 'preserve pending review', 'correction not approved')
missing_approval_state = [re.search(r'GRID-[DBL]\d+', line).group() for line in intervention_rows if not any(marker in line for marker in approval_markers)]
print('interventions=', len(intervention_rows))
print('interventions_without_test=', missing_tests)
print('interventions_without_pending_or_blocked_state=', missing_approval_state)

open_section = verification.split('### 1.1 Open verification items', 1)[1].split('## 2.', 1)[0]
open_rows = [line for line in open_section.splitlines() if re.match(r'^\| `GRID-F\d+`', line)]
print('open_findings=', [re.search(r'GRID-F\d+', line).group() for line in open_rows])
print('open_rows_without_blocks=', [re.search(r'GRID-F\d+', line).group() for line in open_rows if 'blocks ' not in line])
normalized_intervention = ' '.join(intervention.split())
print('phase_separation=', all(phrase in normalized_intervention for phrase in ('does not authorize source changes', 'not implemented by this audit', 'implementation belongs to later approved phases')))
'@ | .venv\Scripts\python.exe -
```

Observed output:

```text
F_ids= GRID-F01,GRID-F02,GRID-F03,GRID-F04,GRID-F05,GRID-F06,GRID-F07
F_missing_or_extra= []
D_ids= GRID-D01,GRID-D02,GRID-D03,GRID-D04,GRID-D05,GRID-D06,GRID-D07,GRID-D08,GRID-D09,GRID-D10
D_missing_or_extra= []
B_ids= GRID-B01,GRID-B02,GRID-B03,GRID-B04,GRID-B05,GRID-B06,GRID-B07
B_missing_or_extra= []
L_ids= GRID-L01,GRID-L02,GRID-L03,GRID-L04,GRID-L05,GRID-L06,GRID-L07,GRID-L08,GRID-L09
L_missing_or_extra= []
T_ids= GRID-T01,GRID-T02,GRID-T03,GRID-T04,GRID-T05,GRID-T06,GRID-T07,GRID-T08,GRID-T09,GRID-T10,GRID-T11,GRID-T12,GRID-T13,GRID-T14,GRID-T15,GRID-T16,GRID-T17,GRID-T18,GRID-T19,GRID-T20
T_missing_or_extra= []
cross_kind_collisions= 0
undefined_references= []
interventions= 26
interventions_without_test= []
interventions_without_pending_or_blocked_state= []
open_findings= ['GRID-F02', 'GRID-F04', 'GRID-F06', 'GRID-F07']
open_rows_without_blocks= []
phase_separation= True
```

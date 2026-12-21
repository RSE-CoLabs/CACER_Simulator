# Preliminary Interface Contracts

| Field | Value |
|---|---|
| Section / scope | `CENTRAL` - producer/consumer contracts across the whole simulator |
| Audit step(s) | Step 1: Repository Decomposition and Audit Scope |
| Owner / reviewer | Audit coordinator role; joint interface reviewers are the assigned producer and consumer section owners |
| Source baseline | Commit `d3df39947264eabfadfe27d39160a7741dcabf62`, pushed to `origin/temp` |
| Environment | Windows host; Python 3.11.9 `.venv`; complete main and grid baseline executions passed |
| Artifact status | Approved as the Gate A preliminary contracts by audit coordinator Giulia Giacomini on 2026-12-21; scientific verification remains open |
| Last updated | 2026-12-21 |

These are preliminary contracts reconstructed from names, comments, configuration, and direct code observations. Units and intended semantics marked **unknown** must be confirmed by the producer and consumer owners; they are not inferred from variable names alone.

Runtime evidence confirms configuration parsing, dependency availability, calendar calculation, principal imports, complete main/reporting execution, and complete annual grid execution. Successful execution and structural outputs do not by themselves verify physical units or scientific interpretation.

## Meaning of preliminary acceptance

The audit coordinator accepted `INT-01` through `INT-12` as preliminary contracts on 2026-12-21. This acceptance:

- confirms that the identified interfaces and documented unknowns are sufficient to proceed beyond Step 1;
- does not approve the current units, signs, formulas, transformations, or scientific semantics as correct;
- leaves the documented unknowns open for investigation by the assigned researchers during the relevant section audits in Steps 2-8;
- requires cross-section discrepancies to be escalated for joint review; and
- expects the contracts to be reconciled, revised where evidence requires, and formally reviewed during Steps 9-10.

| ID | Producer | Consumer | Quantity / structure | Units and time convention | Evidence | Unknowns / joint review |
|---|---|---|---|---|---|---|
| `INT-01` | `GEN.generate_calendar()` | LOAD, PV, FIN, HVAC, notebooks | Calendar DataFrame with `datetime`, plus monthly calendar | `config.yml:delta_t` is `15Min` or `1H`; calendar starts at configured `start_date` and spans `project_lifetime_yrs` | `src/Functions_General.py:126-167`; `config.yml` | Leap-day and end-boundary policy; confirmation of whether all consumers use the same calendar |
| `INT-02` | LOAD emulator | ENERGY / HVAC integration | User time-series load profiles, persisted CSVs and/or in-memory DataFrames | Energy per timestep is implied by `Eprel` and 15-minute/hour branches; exact unit and index schema require confirmation | `src/Functions_Load_Emulator_and_DSM.py:799-1030`; `src/Functions_Energy_Model.py:302-305` | Profile column naming, kWh versus kW, missing-value semantics |
| `INT-03` | PV productivity functions | ENERGY | Per-user or per-generator generation profile indexed by `datetime` | PV functions resample using configured timestep; `pv_derating_factor` is a configured p.u. factor | `src/Functions_Energy_Model.py:482-587,971-1243`; `config.yml` | AC/DC convention, exact energy unit, timezone/location convention, representative weather source |
| `INT-04` | ENERGY `CACER_energy_flows()` | FIN | Per-user flow CSV with `Eprel`, `Eut`, `Eprod`, `Eimm`, `Eaut`, `Eaut_PV`, `Eaut_batt`, `Eperdite` | Energy per timestep; finance branches multiply/aggregate based on `delta_t` | `src/Functions_Energy_Model.py:250-423`; `src/Functions_Financial_Model.py:71-113,368-396` | Sign convention, loss treatment, whether all columns are always populated, project-lifetime indexing |
| `INT-05` | ENERGY `CACER_shared_energy*()` | FIN / REPORT | Hourly/monthly shared-energy and valuation/incentive tables | Functions and config names distinguish hourly and monthly outputs; exact formulas and unit scaling deferred to later steps | `src/Functions_Energy_Model.py:1488-1863`; `config.yml` | Hourly aggregation from 15-minute data, tariff/incentive period semantics, missing values |
| `INT-06` | HVAC non-optimized/optimized paths | ENERGY | HVAC electricity consumption merged with user load | `delta_t` controls 0.25 h versus 1 h factors; exact output column and merge policy require confirmation | `src/hvac_functions/functions/non_optimized.py:40-221`; `src/hvac_functions/functions/optimized.py:29-264`; `config.yml` | Whether HVAC outputs replace or add to `filename_carichi`; centralized condominium allocation |
| `INT-07` | ENERGY exchange profile | GRID | POD/user exchange time series consumed by network mapping | GRID converts kWh/timestep to kW, then kW to MW; reactive power is derived from power factor | `src/Functions_Grid_Simulator_2.py:446-518`; `config.yml:filename_pod_energy_exchange` | Sign convention, source column/POD alignment, whether input is net exchange or load-only |
| `INT-08` | GRID network construction | GRID time-series solver | pandapower network tables: buses, loads, generators, lines, transformers | Electrical quantities in pandapower MW/Mvar/p.u.; network schema from Excel/config | `src/Functions_Grid_Simulator_1.py:45-448`; `src/Functions_Grid_Simulator_2.py:638-749` | Network naming and mapping invariants; handling missing PODs and non-convergence |
| `INT-09` | FIN tariff/market/RID/incentive inputs | FIN bill and cash-flow functions | YAML/CSV/XLSX tariff, market, fee, PUN/PZO and registry structures | Tariff values include €/kWh and €/MWh fields in source comments/code; time varying by month/year and tariff band | `src/Functions_Financial_Model.py:25-234,638-1030`; `files/mercato.yml`; `files/incentives/CER_fees.yml`; `files/PZO/`; `files/RID/` | Original provenance, regulatory version, currency/unit consistency, scenario applicability |
| `INT-10` | FIN and ENERGY persisted outputs | REPORT | CSV/XLSX/Pickle result files and report tables | File schemas are configured in `config.yml`; report interpretation is notebook-specific | `5. Reporting.ipynb`; `config.yml`; `src/Functions_Grid_Simulator_2.py:866-923` | Required output set for a representative baseline and reproducible report generation |
| `INT-11` | GEN/user registry | ENERGY BESS | Battery capacity, DoD, round-trip efficiency, prior SOC and battery flow columns | Capacity in kWh; `dod=0.8`; round-trip efficiency `0.9`; 15-minute state evolution | `users CACER.xlsx`; `config.yml`; `src/Functions_Energy_Model.py:34-106,140-248` | Initial SOC is implemented as 20% of capacity; battery-to-grid is disabled in the baseline; owners must confirm these preliminary semantics |
| `INT-12` | Grid initializer/example network | GRID solver | Companion 59-POD exchange profile generated from the example-network load registry | Generated at 15 minutes, aggregated by the grid solver to 8,760 hourly energy values and converted to MW/Mvar | `src/Functions_Grid_Simulator_2.py:446-518,923-982`; `files/grid/0. input_data/example_network.xlsx` | The composite baseline boundary is accepted; end-to-end integration with the main two-user CACER exchange profile remains unverified |

## Interface review requirements

1. Giulia (`LOAD`), Federico (`PV`/`ENERGY`), and Enrico (`HVAC`) jointly confirm time index, timestep energy units, and missing-value semantics.
2. Federico (`ENERGY`/`FIN`) confirms sign conventions, loss columns, aggregation factors, and project-lifetime indexing, with coordinator review for the cross-section contract.
3. Federico (`ENERGY`) and Giulia (`GRID`) jointly confirm whether the grid input is load, generation, or net exchange and how POD identifiers map to network loads.
4. Federico (`FIN`) and the audit coordinator identify authoritative versions and provenance for tariff, incentive, market, PUN/PZO, and RID inputs.
5. Federico (`REPORT`) confirms the minimum persisted output set and schema needed to reproduce the baseline report.
6. Enrico (`GEN`) and Federico (`ENERGY`) confirm the preliminary BESS state/efficiency contract.
7. Federico (`ENERGY`), Giulia (`GRID`), and the coordinator investigate and reconcile end-to-end integration between the main two-user CACER case and the grid model.

## Step 1 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Principal producer-consumer interfaces identified | `PASS` | `INT-01` through `INT-12` |
| Quantities, structures, units and time conventions recorded | `PASS` | Known preliminary semantics and unresolved fields are explicitly recorded; verification is deferred to section and cross-section audit steps |
| Known unknowns and joint reviews assigned | `PASS` | Named section researchers and required producer-consumer reviews are listed above |
| Contracts agreed at preliminary level | `PASS` | The audit coordinator accepted `INT-01` through `INT-12` on 2026-12-21 with their documented unknowns explicitly retained for later investigation |

Runtime support status: `PASS` for dependency availability, configuration/calendar calculations, complete main/reporting execution, and annual grid execution with zero non-converged timesteps. Preliminary contract agreement is `PASS`; scientific verification of the documented unknowns remains open for later audit steps.

## Gate A approval record

The unresolved unit/sign/time semantics in `INT-02`, `INT-04`, `INT-06`, `INT-07`, `INT-11`, and `INT-12` block later scientific conclusions, not technical completion of Step 1. Gate A passed on 2026-12-21 with these fields explicitly retained for investigation by the assigned researchers and joint interface reviewers during Steps 2-10.

| Required decision | Status |
|---|---|
| Coordinator approves section scopes, researcher assignments, and joint-review duties | Accepted on 2026-12-21; recorded as `PASS` in the Repository Functional Map |
| Coordinator accepts `INT-01` through `INT-12` as preliminary contracts, including explicit unknowns | Accepted on 2026-12-21; unknowns retained for Steps 2-10 |
| Coordinator accepts the two-user main scenario plus companion 59-POD grid scenario as the baseline boundary | Accepted on 2026-12-21 with the conditions recorded below |

### Accepted composite baseline conditions

The audit coordinator accepted the composite baseline boundary on 2026-12-21 on the following basis:

- Grid functionality is adequately exercised for the Step 1 baseline.
- End-to-end integration between the two-user CACER case and the grid model is not yet demonstrated.
- That integration remains assigned to the ENERGY-GRID interface audit and centralized reconciliation in Steps 9-10.


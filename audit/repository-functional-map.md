# Repository Functional Map and Audit Assignments

| Field            | Value                                                                                                                                                                                 |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Section / scope  | `CENTRAL` - whole CACER Simulator, repository decomposition and Step 1 scope                                                                                                        |
| Audit step(s)    | Step 1: Repository Decomposition and Audit Scope                                                                                                                                      |
| Owner / reviewer | Audit coordinator role owns centralized coordination; section researchers are assigned in Section 3                                                                                 |
| Source baseline  | Git commit `d3df39947264eabfadfe27d39160a7741dcabf62`, pushed to `origin/temp` |
| Environment      | Windows host; Python 3.11.9 installed at `C:\Users\Giacomini\AppData\Local\Programs\Python\Python311`; repository virtual environment `.venv` created and requirements installed. |
| Artifact status  | Approved by audit coordinator Giulia Giacomini on 2026-12-21; Gate A passed                                                                                                           |
| Last updated     | 2026-12-21                                                                                                                                                                            |

## 1. Repository inventory

The reference commit contains the authorized removal of two obsolete v2-only Python scripts, leaving 28 retained Python files and 5 notebooks. There is no tracked `tests/` directory or test-like Python path. The README describes a `documentation/` tree, but no such tracked tree exists at the reference commit.

| Area                                   | Contents and responsibility                                                                                                                                                                                                         |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Root entry/tutorial layer              | `0. Tutorial_CACER_simulator.ipynb`, `1. Tutorial_photovoltaic_simulator.ipynb`, `2. Tutorial_domestic_load_emulator_v1.ipynb`, `4. Tutorial_power_flow_simulator.ipynb`, `5. Reporting.ipynb` |
| Shared orchestration and configuration | `config.yml`, `src/Functions_General.py`, `src/__init__.py`, `src/setup_venv.py`, `requirements.txt`                                                                                                                      |
| Energy and PV                          | `src/Functions_Energy_Model.py`; `files/gen_pv/`, `files/energy/`, `files/general/`, user/plant registries and matrices                                                                                                     |
| Load emulation and DSM                 | `src/Functions_Load_Emulator_and_DSM.py`, the DSM optimizer under `files/energy/input/DSM_optimizer/`, and retained v1 workbook inputs                                                                                           |
| Financial and tariff model             | `src/Functions_Financial_Model.py`, `files/finance/`, `files/incentives/`, `files/PZO/`, `files/RID/`, `files/mercato.yml`                                                                                              |
| Grid model                             | `src/Functions_Grid_Simulator_1.py`, `src/Functions_Grid_Simulator_2.py`, `files/grid/0. input_data/example_network.xlsx`, report templates and parameters                                                                    |
| HVAC                                   | `src/hvac_functions/`: building/heat-pump classes, thermal-load and weather functions, optimized/non-optimized paths, MILP helpers, and building/heat-pump YAML configuration                                                     |
| Outputs and presentation               | `assets/`, `files/*/.gitkeep` output locations, report templates, and notebook/reporting cells                                                                                                                                  |

## 2. Principal execution stages

The repository is notebook-led. The principal CACER path observed in `0. Tutorial_CACER_simulator.ipynb` is:

1. Import shared, energy, financial, load-emulator, and HVAC modules.
2. Generate calendars and registry/configuration inputs (`generate_calendar()`, user/plant setup).
3. Generate or load user demand through the retained v1 `run_load_emulator()` path, including DSM when enabled per user.
4. Generate PV productivity and generator profiles through the energy-model functions.
5. Calculate user energy flows (`CACER_energy_flows()`), including separate vectorized no-storage and timestep-dependent BESS paths.
6. Calculate bills (`create_users_bill()`), shared energy and valuations (`CACER_shared_energy()`), incentives/RID aggregations, and financial outputs.
7. Add non-optimized HVAC demand through `src/hvac_functions/functions/non_optimized.py`; retain the MILP-based optimized path as an alternative mode.
8. Build the configured example pandapower network and run its companion 59-POD time-series power-flow scenario through the grid tutorial and `Functions_Grid_Simulator_2.py`.
9. Generate notebook/report outputs through `5. Reporting.ipynb` and configured report templates.

This was initially a static execution map; complete main and grid execution is now runtime-confirmed.

### Runtime confirmation

The following bounded diagnostics were executed against the proposed baseline:

| Diagnostic                    | Command / inputs                                                                      | Observed result                                                                                                                                                                     |
| ----------------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Configuration parse           | `.venv\Scripts\python.exe -c "import yaml; ..."`; `config.yml`                    | `PASS`: YAML parsed; `start_date=2026-01-01`, `project_lifetime_yrs=1`, `delta_t=15Min`, `type_of_cacer=CER`, 122 configuration keys; obsolete v2 selector absent |
| Dependency imports            | `.venv\Scripts\python.exe -c "import importlib.util; ..."`                          | `PASS`: pandas, numpy, PyYAML, pvlib, pandapower, PuLP, xlwings, and pytest import specifications found                                                                           |
| Dependency consistency        | `.venv\Scripts\python.exe -m pip check`                                             | `PASS`: `No broken requirements found.`                                                                                                                                         |
| Calendar baseline calculation | `.venv\Scripts\python.exe -c "...pd.date_range..."`; `files/general/fasce.csv`    | `PASS` for independent calculation: 35,040 15-minute timestamps from `2026-01-01 00:00:00` through `2026-12-31 23:45:00`; 1,152 timestamp-level Italian holiday flags         |
| Initial package import smoke test (historical) | `.venv\Scripts\python.exe -c "importlib.import_module(...)"`; all principal modules | `RESOLVED` by the post-cleanup package import: the initial attempt failed with `ModuleNotFoundError: No module named 'src.Functions_Load_Emulator_v2'` |
| Initial baseline notebook execution (historical) | `.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute "0. Tutorial_CACER_simulator.ipynb" ...`; committed `config.yml` | `RESOLVED` by the complete main baseline: the initial attempt stopped in the import cell at `src/Functions_Energy_Model.py:3` before simulation |
| Post-cleanup package import | `.venv\Scripts\python.exe -c "import src; import src.Functions_Energy_Model, ..."`; committed baseline after authorized stale-reference removal | `PASS`: principal simulator modules import successfully |
| Post-cleanup baseline retry (historical) | Same notebook execution command; 600-second cell timeout | `RESOLVED` by the complete main baseline: the retry advanced beyond imports but stopped at the obsolete `%run Reporting.ipynb` invocation |
| Complete main baseline | Main notebook via nbconvert; approved DSM/BESS inputs | `PASS`: 28 executed cells, no errors; DSM, HVAC, BESS, finance, and reporting outputs generated |
| Complete grid baseline | Grid notebook via nbconvert; example network and generated POD profiles | `PASS`: 6 executed cells, no errors; 8,760 timesteps, zero non-convergence, result pickle generated |

The failed attempts remain recorded for traceability. Authorized baseline interventions resolved the import, reporting, grid-schema, zero-impedance representation, and workbook-restoration blockers. Complete baseline execution now passes.

## 3. Functional sections, ownership, profile, and criticality

Section IDs and researcher assignments are recorded below. Criticality is based on downstream scientific and functional impact, not code size.

| ID         | Section and included functionality                                                                    | Principal files                                                                                                 | Profile                               | Criticality | Assigned researcher |
| ---------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------- | ----------- | ----------------- |
| `GEN`    | Configuration, calendars, registries, filesystem/output helpers, scenario setup                       | `config.yml`; `src/Functions_General.py`                                                                    | Shared infrastructure / orchestration | High        | Enrico            |
| `LOAD`   | Retained v1 appliance-level demand emulation, user profiles, and DSM optimizer                         | `src/Functions_Load_Emulator_and_DSM.py`; `files/energy/input/DSM_optimizer/`                               | Scientific/data processing            | High        | Giulia            |
| `PV`     | Location, weather, PV-system selection, irradiance/productivity, resampling and derating              | `src/Functions_Energy_Model.py` (`simulate_*productivity`, `weather_data*`)                               | Scientific model                      | High        | Federico          |
| `ENERGY` | User energy balances, BESS state, CACER shared energy, exchange profiles                              | `src/Functions_Energy_Model.py` (`CACER_energy_flows`, `CACER_shared_energy*`, `BESS`)                  | Scientific model                      | High        | Federico          |
| `HVAC`   | Building thermal loads, heat pumps, weather, autonomous/centralized and optimized/non-optimized modes | `src/hvac_functions/`                                                                                         | Scientific model                      | High        | Enrico            |
| `FIN`    | Bills, tariffs, incentives, RID, CACER fees, cash flows, DCF and aggregation                          | `src/Functions_Financial_Model.py`; `files/finance/`, `files/incentives/`, `files/PZO/`, `files/RID/` | Scientific model / reporting          | High        | Federico          |
| `GRID`   | Network construction, profile conversion, pandapower power flow, violations and reports               | `src/Functions_Grid_Simulator_1.py`, `src/Functions_Grid_Simulator_2.py`                                    | Scientific model / integration        | High        | Giulia            |
| `REPORT` | Notebook-based result inspection and document/report generation                                       | `5. Reporting.ipynb`, report templates, `assets/`                                                           | Reporting                             | Medium      | Federico          |
| `COORD`  | Cross-section contracts, baseline, issue consolidation and approvals                                  | `audit/`                                                                                                      | Orchestration                         | High        | Audit coordinator |

### Shared responsibilities

- `GEN` owns `config.yml` interpretation, calendar/time indexing, registries, scenario setup, and output-folder helpers; all model sections consume these contracts.
- `ENERGY` owns the canonical user energy-flow columns (`Eprel`, `Eut`, `Eprod`, `Eimm`, `Eaut`, `Eaut_PV`, `Eaut_batt`, `Eperdite`) produced by `CACER_energy_flows()`.
- `LOAD`, `PV`, `HVAC`, and `FIN` each produce or consume time-indexed energy data and therefore require joint interface review.
- `GRID` owns conversion from user/POD exchange data to network active/reactive power and is a downstream consumer of energy data, not a replacement for the energy balance.
- `REPORT` consumes persisted outputs and must not be treated as the computational source of truth.

## 4. Operating modes included in the approved baseline

| Mode                                                | Evidence                                                              | Baseline treatment                                                                                     |
| --------------------------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| CACER type `CER`, `AUC`, `AID`, `NO_CACER`  | `config.yml:type_of_cacer`; tutorial scenario cell                  | `CER` is the approved reference case; retain the others as supported alternatives |
| 15-minute and hourly timestep                       | `config.yml:delta_t`; calendar and HVAC branches                    | 15-minute main baseline; hourly grid aggregation; other timestep combinations remain alternatives       |
| Retained load emulator v1                           | `run_load_emulator()`                                               | Required and executed |
| DSM disabled/simple DSM                             | `run_load_emulator()`                                               | Simple DSM enabled for `household_small_1` and executed |
| PV productivity and existing PV profile consumption | PV tutorial and energy-model `simulate_*` functions                 | PV productivity generation executed; existing-profile consumption remains an alternative               |
| No storage and BESS storage                         | `CACER_energy_flows()` branches                                     | 3 kWh self-consumption BESS executed; no-storage remains a supported alternative; battery-to-grid is disabled |
| HVAC absent, non-optimized, optimized/MILP          | `Cacer`, `non_optimized()`, `optimized()`                       | Non-optimized HVAC required and executed; optimized/MILP remains an alternative mode |
| Grid construction and time-series power flow        | `4. Tutorial_power_flow_simulator.ipynb`, `load_flow_simulator()` | Required and executed for 8,760 hourly timesteps |
| Notebook reporting                                  | `5. Reporting.ipynb` and report templates                           | Required and executed; `CER_test.docx` generated |

BESS is enabled with 3 kWh capacity on the 3 kW prosumer and executed. The baseline produced 717.2304 kWh absolute battery self-consumption contribution and 80.4252 kWh absolute storage losses.

### Main versus grid scenario boundary

The main baseline uses two active CACER users. The configured grid workflow is a companion scenario: it temporarily derives 59 POD users from `files/grid/0. input_data/example_network.xlsx`, generates their exchange profile, runs 8,760 hourly power flows, and restores the two-user workbook. The audit coordinator accepted this composite boundary on 2026-12-21 with the following conditions:

- Grid functionality is adequately exercised for the Step 1 baseline.
- End-to-end integration between the two-user CACER case and the grid model is not yet demonstrated.
- That integration remains assigned to the ENERGY-GRID interface audit and centralized reconciliation in Steps 9-10.

## 5. Scope exclusions and unresolved reachability

- No further decluttering, scientific correction, systematic testing, mathematical reconstruction, or interface adjudication is authorized by completing Step 1. The source changes already present were separately authorized prerequisites for baseline execution.
- Generated outputs, caches, and empty output directories are inventory items but are not baseline inputs.
- The README-referenced documentation site is excluded from the executable baseline because it is absent at the analyzed revision.
- Static wildcard imports and notebook execution order leave some reachability unresolved; section owners must confirm paths during Steps 2-8.

## 6. Step 1 checklist status

| Check                                                                                             | Status   | Evidence / limitation                                                                                         |
| ------------------------------------------------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------- |
| Identify packages, modules, entry points, scripts, configurations, datasets, tests, documentation | `PASS` | Inventory above; no tracked tests and no tracked documentation tree were observed                             |
| Map principal repository execution stages and dependencies                                        | `PASS` | Notebook sequence, cross-module imports, and complete main/grid executions are recorded                       |
| Group files into section-specific, shared, and orchestration responsibilities                     | `PASS` | Section table above                                                                                           |
| Assign ownership and included/excluded functionality                                              | `PASS` | Section 3 assigns GEN/HVAC to Enrico, LOAD/GRID to Giulia, PV/ENERGY/FIN/REPORT to Federico, and centralized work to the audit coordinator role; Section 5 records exclusions |
| Assign profile and scientific criticality                                                         | `PASS` | Section table above; criticality is provisional until owner review                                            |
| Identify alternative operating modes and baseline features                                        | `PASS` | The responsible human approved committed `config.yml` defaults as the reference case and required DSM, HVAC, BESS, grid, and reporting coverage on 2026-12-21 |
| Identify principal producer-consumer interfaces                                                   | `PASS` | See [preliminary interface contracts](preliminary-interface-contracts.md)                                      |
| Record revision, environment, configurations, datasets, outputs                                   | `PASS` | Revision plus authorized changes, environment, exact inputs, executed notebooks, and generated outputs are recorded |
| Assign researchers and interfaces requiring joint review                                          | `PASS` | Researchers are assigned in Section 3; each interface is jointly assigned to its producer and consumer section owners in `preliminary-interface-contracts.md` |

## 7. Step 1 exit gate and Stage B authorization

**Status: COMPLETE — GATE A PASSED.** Audit coordinator Giulia Giacomini approved the Step 1 artifacts and baseline at commit `d3df39947264eabfadfe27d39160a7741dcabf62` on 2026-12-21. The commit is synchronized with `origin/temp`.

Assigned researchers are authorized to proceed independently with Steps 2-8 for their sections:

- Enrico: `GEN`, `HVAC`
- Giulia: `LOAD`, `GRID`
- Federico: `PV`, `ENERGY`, `FIN`, `REPORT`

Researchers must retain the approved baseline and preliminary contracts, coordinate the assigned joint interfaces, and escalate consequential cross-section findings to the audit coordinator. Independent expected results, random-seed policy, documented contract unknowns, and two-user ENERGY-GRID integration remain later-step audit work; they do not reopen Gate A unless new evidence invalidates the baseline.

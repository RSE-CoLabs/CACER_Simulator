# Reference Baseline

| Field | Value |
|---|---|
| Section / scope | `CENTRAL` - common baseline for the whole CACER Simulator |
| Audit step(s) | Step 1: Repository Decomposition and Audit Scope |
| Owner / reviewer | Audit coordinator role; section researchers and joint interface reviewers assigned in `repository-functional-map.md` and `preliminary-interface-contracts.md` |
| Source baseline | Commit `e62b6cb92ecbc323edc60035063285b565fc7375` plus authorized working-tree baseline interventions recorded below |
| Environment | Windows; Python 3.11.9 in `.venv`; pinned requirements installed; complete main and grid notebooks executed successfully |
| Artifact status | Draft; not reviewed or approved by a named human |
| Last updated | 2026-12-21 |

## Baseline definition

The generated reference baseline uses the commit above plus the authorized working-tree interventions required to make the approved scenario executable:

- Main configuration: `config.yml`
- Simulation start: `2026-01-01`
- Project lifetime: `1` year
- Timestep: `15Min`
- Location: `Milano`
- CACER type: `CER`
- Load emulator: retained v1 path
- Market scenario: `dossier_rivisto_2`
- Storage parameters: `dod=0.8`, `round_trip_efficiency=0.9`
- DSM reference input: `household_small_1`, `load_profile_id=emulated profile`, `flag_DSM=true`
- BESS reference input: `household_small_prosumer`, PV `3 kW`, battery `3 kWh`
- HVAC reference input: both active user types have `heat_load=true`, autonomous HVAC
- Main execution: `0. Tutorial_CACER_simulator.ipynb`, including `5. Reporting.ipynb`
- Grid execution: `4. Tutorial_power_flow_simulator.ipynb` using `files/grid/0. input_data/example_network.xlsx`

The responsible human approved the committed `config.yml` values as the reference case on 2026-12-21. Required coverage includes DSM, HVAC, BESS, grid analysis, and reporting. This approval defines audit execution scope; it does not approve any scientific conclusion or source change.

## Required baseline inputs and outputs

### Tracked input candidates

- User and plant registry/workbooks: `users CACER.xlsx`, `files/inputs_FM.xlsx`, registry/membership/operation files when present.
- General reference data: `files/general/comuni_italiani.csv`, `files/general/fasce.csv`.
- Retained load-emulator v1 workbooks under `files/energy/input/load_emulator/input_emulator_v1/`.
- DSM data under `files/energy/input/DSM_optimizer/`.
- PV/grid/HVAC configuration and example network files.
- Market, incentive, PZO, RID, and report configuration files.
- Building and heat-pump YAML configurations under `src/hvac_functions/config/`.

### Generated outputs at the reference commit and working tree

The analyzed commit contains no completed baseline run. The authorized working tree now contains a complete generated baseline:

- Calendars and registries referenced by `config.yml`, including `files/general/calendar.csv`, `files/general/monthly_calendar.csv`, and several registry files.
- PV output files under `files/gen_pv/`.
- Energy flow, shared-energy, incentive, and emulated-load outputs under `files/energy/`.
- Finance matrices/results under `files/finance/` and `files/results_finance/`.
- HVAC weather data under `files/HVAC/weather_data/`.
- Grid network/result outputs under `files/grid/1. network/` and `files/grid/2. results/`.
- Executed notebook evidence at `C:\Users\Giacomini\.copilot\session-state\33561116-3635-4327-a483-420f0d0d14f2\files\baseline-execution.ipynb` and `grid-baseline-execution.ipynb`.
- Generated report `files/results_finance/CER_test.docx` and archived scenario folder `files/results_finance/CER_test/`.

The initial path inventory found 54 absent configured file/folder literals. Successful execution confirms that many are generated outputs. Any paths still absent require later classification as optional inputs/outputs or stale configuration; they do not block this baseline run.

## Environment and reproducibility record

| Item | Recorded value |
|---|---|
| Host | Windows |
| Git revision | `e62b6cb92ecbc323edc60035063285b565fc7375` |
| Declared Python | 3.11 (`README.md`) |
| Dependency declaration | `requirements.txt` with pinned packages including pandas, numpy, pvlib, pandapower, PuLP, xlwings, PyYAML, pytest |
| Actual interpreter check | `.venv\Scripts\python.exe --version` -> `Python 3.11.9` |
| Configuration | `config.yml` defaults plus approved DSM/BESS changes in `users CACER.xlsx` |
| Randomness | Load/HVAC code contains random generation; no explicit seed was configured, so generated numeric values are not yet a deterministic regression oracle |
| Baseline outputs | Generated successfully in the working tree and preserved executed notebooks |
| Test suite | No tracked test directory or test-like Python files observed |

### Working-tree baseline identity

The baseline is reproducible from base commit `e62b6cb92ecbc323edc60035063285b565fc7375` plus the authorized local changes. Until those changes are committed, the following SHA-256 values identify the principal executable inputs:

| File | SHA-256 |
|---|---|
| `config.yml` | `3e204fc9bbd1879d30d6f2a39d9191aebfa5f82430ab0c07de6ff569a5c42a13` |
| `users CACER.xlsx` | `0bcc2e33f3fc578b450058f711eae8238fc1a791f1feb9c951ed8ba3eb8edd87` |
| `0. Tutorial_CACER_simulator.ipynb` | `0c32551386320ca34f2ff82ade7bd2e6a822410d992451e28f1919f0cd8d7656` |
| `4. Tutorial_power_flow_simulator.ipynb` | `077cb8266afaa2d5a6f4c6764f0a1c5e8a86e4777efb109f44db78b2cdad4339` |
| `src/Functions_Energy_Model.py` | `0191284e03b575eb3a7083d23f0e677989130a92888f4277214e2b0f7fa61eed` |
| `src/Functions_General.py` | `85a16403416d1e03de6a1d8746691087791cba4941a64900da2956e18d386420` |
| `src/Functions_Grid_Simulator_1.py` | `00178f07020176502b454e1e7476cc313f268a7de713b7716dfb9da22e0389bb` |
| `src/Functions_Grid_Simulator_2.py` | `7ae4384a22ba19851a84e7b7589da1d3ae22909e8201b2b63d14ac337292e06b` |

Principal evidence hashes:

| Artifact | SHA-256 |
|---|---|
| Executed main notebook | `9a3ce31dc0ae50d78e4505e211d0df6bf3e9d73f92485e77095b8a14bf52d3a5` |
| Executed grid notebook | `8c215e38f92b096b14a71193fc8a74f8478a20dd4f39c3c763d102fa4d2de132` |
| `files/results_finance/CER_test.docx` | `278f2a547c2cd4a84798df1fc4e2559ccd45f263ccab8bcc47b88899cc5c10c0` |
| `files/grid/2. results/example_case.pkl` | `fd550bed931c335f34e2ffcc528bfbea7a94ccf9970f471ff084b2d6914918d1` |

## Runtime execution record

| ID | Diagnostic | Command / inputs | Expected | Observed |
|---|---|---|---|---|
| `RUN-01` | Environment and dependency consistency | `.venv\Scripts\python.exe --version`; `.venv\Scripts\python.exe -m pip check`; core import specifications | Python 3.11; no broken requirements; core modules importable | `PASS`: Python 3.11.9; `No broken requirements found`; pandas, numpy, PyYAML, pvlib, pandapower, PuLP, xlwings, pytest available |
| `RUN-02` | Baseline configuration parse | `.venv\Scripts\python.exe -c "...yaml.safe_load(config.yml)..."` | Configuration parses and exposes the approved baseline values | `PASS`: 122 keys; `2026-01-01`, 1 year, `15Min`, `CER`; obsolete v2 selector absent |
| `RUN-03` | Calendar calculation | Independent pandas calculation using `config.yml` and `files/general/fasce.csv` | One year of 15-minute timestamps, beginning at configured start | `PASS`: 35,040 timestamps; first `2026-01-01 00:00:00`, last `2026-12-31 23:45:00` |
| `RUN-04` | Initial package import (historical) | Import principal simulator modules through `.venv` | `src` package and principal modules import successfully | `RESOLVED by RUN-06`: the original attempt failed with `ModuleNotFoundError: No module named 'src.Functions_Load_Emulator_v2'` |
| `RUN-05` | Initial baseline notebook execution (historical) | `.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute "0. Tutorial_CACER_simulator.ipynb" --output "baseline-execution.ipynb" --output-dir "<session-files>" --ExecutePreprocessor.timeout=120`; committed `config.yml`; no seed reached | Execute the configured reference case and reach required DSM, HVAC, BESS, grid, and reporting coverage | `RESOLVED by RUN-08`: the original attempt failed in the import cell at `src/Functions_Energy_Model.py:3` before model execution |
| `RUN-06` | Post-cleanup package import | `.venv\Scripts\python.exe -c "import src; import src.Functions_Energy_Model, ..."` | Principal retained modules import without v2 | `PASS`: principal imports completed |
| `RUN-07` | Post-cleanup baseline retry (historical) | Same nbconvert execution with 600-second cell timeout; approved committed defaults; random seed not fixed | Execute all required baseline coverage and save an executed notebook | `RESOLVED by RUN-08`: the retry generated partial outputs but failed at the obsolete `%run Reporting.ipynb` invocation |
| `RUN-08` | Complete main baseline | `nbconvert --execute "0. Tutorial_CACER_simulator.ipynb"`; 1200-second cell timeout; approved DSM/BESS workbook inputs; no explicit random seed | Complete energy, DSM, HVAC, BESS, finance, and reporting with no cell errors | `PASS`: 28 executed code cells, zero error outputs; DSM file has 35,040 rows; HVAC consumption 5,171.3369 kWh; BESS `|Eaut_batt|` sum 717.2304 kWh and losses 80.4252 kWh; report size 9,642,280 bytes |
| `RUN-09` | Complete grid baseline | `nbconvert --execute "4. Tutorial_power_flow_simulator.ipynb"`; 1200-second cell timeout; generated 59-POD exchange profile | Complete annual power flow and save results | `PASS`: 6 executed code cells, zero error outputs, zero non-converged timesteps; result contains 16 DataFrames, including 8,760×56 bus voltage and 8,760×59 load power |

### Runtime finding

`RUN-04`, `RUN-05`, and `RUN-07` preserve superseded failed-attempt evidence and are not active issues or Gate A blockers. Authorized interventions removed stale v2 references, corrected the reporting filename, aligned grid user columns by name, represented redundant zero-impedance branches through their existing switches, and made workbook restoration failure-safe. `RUN-06`, `RUN-08`, and `RUN-09` confirm their current resolution and technical baseline completion. Successful execution does not independently verify scientific correctness.

## Baseline decisions required from the coordinator

### Blocking for Gate A

1. Accept the exact working-tree baseline identified above, or commit it and replace the working-tree identity with the resulting Git revision.
2. Record the responsible human approver and date.

Completed Gate A decisions:

- The audit coordinator approved the Repository Functional Map, section scopes, researcher assignments, exclusions, and joint-review duties on 2026-12-21.
- The audit coordinator accepted `INT-01` through `INT-12` as preliminary contracts on 2026-12-21. This acceptance retains their documented unknowns for section investigation in Steps 2-8 and cross-section reconciliation in Steps 9-10; it does not validate their scientific semantics.
- The audit coordinator accepted the composite two-user main case plus companion 59-POD grid case as the Step 1 baseline boundary on 2026-12-21, with these conditions:
  - Grid functionality is adequately exercised for the Step 1 baseline.
  - End-to-end integration between the two-user CACER case and the grid model is not yet demonstrated.
  - That integration remains assigned to the ENERGY-GRID interface audit and centralized reconciliation in Steps 9-10.

### Non-blocking follow-up

- Define independent expected results and acceptance criteria during scientific reconstruction and verification.
- Decide whether to persist random seeds for deterministic regression testing.
- Classify remaining absent configured paths during section audits/decluttering.
- Resolve the absent README-referenced documentation tree as a documentation maintenance item.

## Step 1 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Reference Git commit recorded | `PASS` | Commit recorded above |
| Dependencies/environment recorded | `PASS` | Python 3.11.9 `.venv`, requirements installation, core imports, and `pip check` recorded |
| Representative configurations and datasets recorded | `PASS` | Exact configuration, DSM/BESS/HVAC user inputs, grid workbook, and execution notebooks are recorded |
| Available baseline outputs recorded | `PASS` | Complete main/reporting and grid outputs were generated and verified structurally |
| Baseline operating modes identified | `PASS` | Committed defaults are approved as the reference case; DSM, HVAC, BESS, grid analysis, and reporting are required coverage |
| Relevant researchers and joint interfaces assigned | `PASS` | Enrico, Giulia, and Federico are assigned by section; producer-consumer joint reviews are recorded in `preliminary-interface-contracts.md` |

## Step 1 handoff and exit gate

**Proposed status: CONDITIONALLY COMPLETE — READY FOR HUMAN GATE A DECISION.** All technical Step 1 checks and required deliverables are complete. Section scopes, assignments, exclusions, joint-review duties, preliminary contracts, and the composite baseline boundary have been accepted. The only remaining blocking work is the two human decisions listed above. Independent expected results, seed policy, remaining-path classification, documentation cleanup, scientific investigation of preliminary-contract unknowns, and two-user ENERGY-GRID integration are explicitly assigned to later audit work and do not block Gate A. No Step 2 section audit is authorized until the responsible coordinator records approval.


# GRID Functional Map

| Field | Value |
|---|---|
| Section / scope | `GRID` - network construction, exchange-profile conversion, pandapower time-series power flow, violation helpers, and grid result persistence |
| Audit step(s) | Steps 2–5: Execution/data-flow reconstruction; obsolete-code identification; scientific model reconstruction and assessment |
| Owner / reviewer | Giulia (assigned GRID researcher); ENERGY owner and audit coordinator required for `INT-07`/`INT-12` interface review |
| Source baseline | Approved Step 1 reference commit `d3df39947264eabfadfe27d39160a7741dcabf62`; Step 5 analyzed HEAD `40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9`; current local changes are limited to GRID audit artifacts |
| Environment | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; approved `config.yml`; `files\grid\0. input_data\example_network.xlsx`; generated `user_type_energy_exchange.csv` and `example_case.pkl` |
| Artifact status | Reviewed by GRID researcher Giulia Giacomini; Step 5 confirmed `COMPLETE` on 2026-12-23 in [scientific-models.md](scientific-models.md); earlier step-specific gate history retained below |
| Last updated | 2026-12-23 |

## 1. Approved boundary and operating modes

The approved Step 1 boundary includes the companion 59-POD grid scenario. It is distinct from the two-user main CACER case: `initialize_load_flow_simulator()` temporarily derives the grid users and their profiles, restores the CACER workbook, and the notebook then runs the network power flow. End-to-end equivalence between the main two-user case and this companion scenario remains assigned to the ENERGY-GRID interface review.

### Researcher-confirmed requirements and future-step handoff

The responsible GRID researcher confirmed the following requirements on 2026-12-23. They resolve intended behavior but do not verify current implementation compliance or authorize source changes:

| ID | Confirmed requirement | Current Step 2 observation | Required later handling |
|---|---|---|---|
| `GRID-REQ-01` | All energy quantities throughout the simulator, including the ENERGY-to-GRID exchange, are timestep energy in `kWh`, never power. Quarter-hourly values are `kWh/15min`; hourly values are `kWh`. | GRID resamples by summation and converts timestep energy to MW before calling pandapower. | Treat the quantity/unit part of `INT-07` as resolved. Later verification must confirm that no path interprets the upstream values as kW. |
| `GRID-REQ-02` | GRID must run for the same configured scenario and users supplied through the canonical CACER user input. | The baseline GRID initialization temporarily replaces the two-user CACER workbook context with a companion 59-POD scenario and reruns upstream calculations. | Record as the primary GRID integration correction for later debugging and testing. |
| `GRID-REQ-03` | If the grid scenario and CACER scenario differ, execution must stop with an actionable error. | No explicit scenario-identity validation is present before the active power-flow path. | Define and test a fail-fast consistency validator during later debugging/testing. |
| `GRID-REQ-04` | GRID must consume existing LOAD/ENERGY outputs and must not rerun PV, LOAD, HVAC, BESS, or exchange calculations. | `initialize_load_flow_simulator()` invokes calendar, registry, LOAD, PV/ENERGY, and exchange-production functions before GRID execution. | Treat the redundant orchestration as a later debugging/decluttering target while preserving required data contracts. |
| `GRID-REQ-05` | The same user-energy semantics must be preserved at the ENERGY-to-GRID boundary. | Step 5 traces `Eprel - Eimm`: positive withdrawal and negative injection. The signed net-load convention is accepted for balanced constant-PQ studies and is numerically equivalent to split load/`sgen` representation in the targeted diagnostic. Canonical scenario identity remains unimplemented. | Step 6/`INT-07` verifies the active boundary trace; `INT-12`, debugging, and testing enforce scenario/POD identity and preserve the signed net-load regression. |
| `GRID-REQ-06` | `config.yml:delta_t` controls GRID execution. | `load_flow_simulator()` currently accepts the default `"1H"` despite configured `15Min`; Step 5 verified pandapower 3.3.2 executes 15-minute inputs, so no dependency exception applies. | Debugging propagates `delta_t`; testing verifies complete 15-minute and supported-hourly execution, timestamp coverage, convergence, extrema, energy preservation, and result schema. |
| `GRID-REQ-07` | Continue auditing GRID plotting and post-processing functions; reconcile their ownership and overlap with REPORT during centralized Steps 9-10. | These functions are present in the GRID modules but are mostly outside the demonstrated annual solver path. | Preserve them during section audit unless later evidence supports another classification; carry the overlap to centralized review. |

Included modes:

- Network construction from the configured Excel workbook, with optional static generators (`create_network(..., flag_gen=False)` in the baseline).
- Current implementation: hourly power-flow simulation over the annual window. Required behavior: `config.yml:delta_t` controls execution; 15-minute pandapower capability is verified.
- Persisted network pickle and result pickle outputs.
- Plotting and post-processing/violation helpers as downstream utilities, not part of the core solver loop.

The older `load_flow_simulator()` implementation retained as a fully commented block in `Functions_Grid_Simulator_2.py` is not an active implementation. The active solver is the later modular path beginning at `load_flow_simulator()` (lines 879-917).

The Steps 4–5 reconstruction and scientific assessment are recorded in
[scientific-models.md](scientific-models.md); this functional map remains the
authoritative source for execution flow and function inventory.

## 2. Entry points and execution sequence

### Notebook-confirmed sequence

`4. Tutorial_power_flow_simulator.ipynb` imports both grid modules, creates the network, initializes the grid scenario, and runs the annual power flow:

1. `create_network(name="example", f_hz=50)` (`Functions_Grid_Simulator_1.py:45-76`)
2. `plot_network()` and `plot_network_vlevel()` (optional notebook output)
3. `initialize_load_flow_simulator()` (`Functions_Grid_Simulator_2.py:923-1005`)
4. `load_flow_simulator("example_case", network)` (`Functions_Grid_Simulator_2.py:879-917`)

### Initialization path

`initialize_load_flow_simulator()` performs the following ordered orchestration:

1. `generate_calendar()`
2. `modify_user_CACER_xlsx()`
3. `generate_users_yml(base=36)`, `generate_plant_yml()`, `membership_matrix()`, and `plant_operation_matrix()`
4. `restore_user_CACER_xlsx()` in a `finally` block
5. `run_load_emulator()`
6. `load_profile_all_users()`
7. `simulate_configuration_productivity()`
8. `CACER_energy_flows()`
9. `export_energy_exchange_profiles_csv()`

The grid module imports these names through `from src.Functions_General import *` and `from src.Functions_Energy_Model import *`. The wildcard imports and notebook execution order are static edges; the complete notebook baseline confirms the intended initialization path was reached, but does not independently confirm each imported helper's internal branch selection.

### Active solver call graph

```text
load_flow_simulator(case_denomination, network)
├── load_configuration()
├── load_time_series(config, "1H")
│   ├── read config["filename_pod_energy_exchange"]
│   ├── parse datetime and select configured annual window
│   └── resample(...).sum()
├── preprocess_profiles(config, network, data_simulation)
│   ├── read config["filename_data"] / sheet "load"
│   ├── map id_pod -> load name and reorder to network.load["name"]
│   ├── convert kWh/timestep -> kW -> MW
│   └── derive q_mvar from power factor
├── initialize_result_buffers(network, n_timesteps)
├── run_time_series_pf(network, time_index, df_P, df_Q, buffers)
│   ├── run_single_power_flow(..., first_run)
│   │   └── pandapower.runpp(algorithm="nr", flat/results initialization)
│   └── store_timestep_results(...)
├── build_result_dataframes(...)
└── export_results(...)
    └── export_TS_PF_results(..., config["foldername_result_PF"])
```

`run_time_series_pf()` repeats the solver for every row of the resampled profile. After the first successful run, it uses result initialization and recycle options. `pp.LoadflowNotConverged` is caught per timestep, counted, and printed; no result row is stored for that failed timestep, while the preallocated buffer row remains zero.

## 3. Network construction and data flow

`create_network()` creates an empty pandapower network and calls:

| Function | Input | Transformation / output |
|---|---|---|
| `create_buses()` | Excel `bus` sheet | Creates buses with name, nominal kV, geodata, and voltage bounds |
| `create_ext_grid()` | Excel `ext_grid` sheet | Creates slack/external-grid element attached by bus name |
| `create_trafos()` | Excel `branch(trafo)` sheet | Creates parameterized transformer elements between named buses |
| `create_lines()` | Excel `branch(line)` and `switch` sheets | Creates non-zero-impedance lines; zero-impedance bus pairs are omitted when represented by a bus switch, otherwise a `ValueError` is raised |
| `create_switch()` | Excel `switch` sheet | Creates closed/open bus switches; the active implementation forces `et='b'` |
| `create_loads()` | Excel `load` sheet | Creates PQ loads, computes `q_mvar = p_mw * tan(acos(power_factor))`, and treats `"-"` power factor as 1 |
| `create_static_gens()` | Excel `sgen` sheet, only when requested | Creates static generators; not used by the approved baseline |

The resulting network is deep-copied and saved as `files\grid\1. network\example.p`; the in-memory network is passed to the solver. Network plotting reads the same pandapower tables and writes optional HTML/PNG artifacts.

## 4. Profile input and conversion map

| Stage | Structure / operation | Units and time convention | Evidence |
|---|---|---|---|
| Upstream producer | `export_energy_exchange_profiles_csv()` writes the configured exchange CSV | Timestep energy in `kWh` under `GRID-REQ-01`; notebook documentation describes net user exchange, while exact sign ownership remains an ENERGY-GRID question | `src/Functions_Grid_Simulator_2.py:923-1005`; `4. Tutorial_power_flow_simulator.ipynb`; researcher confirmation 2026-12-23 |
| Load | `pd.read_csv(config["filename_pod_energy_exchange"])`; `datetime` becomes index | Runtime input had 8,760 hourly rows, 2026-01-01 00:00 through 2026-12-31 23:00 | `Functions_Grid_Simulator_2.py:446-468`; targeted diagnostic below |
| Aggregation | `df.resample(resample_interval).sum()` with default `"1H"` | Aggregates input energy values over each hour; no explicit missing-value validation is present | `Functions_Grid_Simulator_2.py:446-468` |
| POD mapping | Excel `load` rows with non-null `id_pod` join the transposed profile, then reorder by `network.load["name"]` | 59 mapped POD/load columns in the baseline | `Functions_Grid_Simulator_2.py:470-518` |
| Active power | Divide by `time_delta / 60`, then by 1000 | Implemented as kWh per timestep -> kW -> MW; at 1-hour input this is kWh/hour -> kW -> MW | `Functions_Grid_Simulator_2.py:503-507` |
| Reactive power | `df_Q = df_P * tan(arccos(power_factor))` | Mvar derived from MW and scalar power factor; `"-"`/missing values become 1 and values are clipped to `[0.01, 1]` | `Functions_Grid_Simulator_2.py:493-518` |
| Solver input | Assign `network.load["p_mw"]` and `network.load["q_mvar"]` before `pp.runpp()` | Pandapower network quantities | `Functions_Grid_Simulator_2.py:638-665` |

Missing PODs are printed as warnings, but the join is an inner join and the subsequent network-name reindex can leave absent loads as `NaN`. No runtime case with missing PODs was exercised here; handling is therefore unresolved rather than classified as a confirmed defect.

## 5. Result data flow and consumers

For each successful timestep, `store_timestep_results()` copies pandapower result columns into preallocated `float32` arrays. `build_result_dataframes()` restores the time index and network element names and returns up to 16 DataFrames:

- External-grid active/reactive power
- Bus voltage, active power, and reactive power
- Line loading, active/reactive losses, and from/to active/reactive flows
- Transformer loading and active/reactive losses
- Load active power
- Generator active power when generators exist

`export_results()` serializes the dictionary to `files\grid\2. results\example_case.pkl`. The notebook and plotting/reporting helpers are downstream consumers. `Functions_Grid_Simulator_1.py` includes voltage, line-loading, transformer-loading, result-analysis, and plotting helpers; the notebook's shown annual path does not invoke these helpers after `load_flow_simulator()`.

## 6. Static versus runtime-confirmed behavior

| Behavior | Status | Evidence |
|---|---|---|
| Notebook imports both grid modules and calls the active entry points in the sequence above | Runtime-confirmed | `audit/reference-baseline.md`, `RUN-09`; notebook cells for network creation, initialization, and `load_flow_simulator()` |
| Network has 56 buses, 1 external grid, 1 transformer, 52 lines, and 59 loads in the retained example | Runtime-confirmed | Targeted diagnostic on the saved `example.p` |
| Annual resampled profile has 8,760 hourly rows and 59 POD columns | Runtime-confirmed | Targeted diagnostic on `user_type_energy_exchange.csv` |
| Profile mapping returns `(59, 8760)` active/reactive matrices and MW-scale values | Runtime-confirmed | Targeted diagnostic invoking `preprocess_profiles()` |
| Annual result dictionary has 16 DataFrames, including `busVoltageTime` with shape `(8760, 56)` | Runtime-confirmed | Targeted diagnostic loading `example_case.pkl` |
| All 8,760 power-flow timesteps converged | Runtime-confirmed in baseline | `audit/reference-baseline.md`, `RUN-09`: zero non-converged timesteps |
| Missing POD, NaN, duplicate timestamp, or malformed power-factor behavior | Unresolved | No targeted negative-input diagnostic was run in Step 2 |
| Main two-user ENERGY exchange is interchangeable with the companion 59-POD grid input | Confirmed non-compliant with intended scenario contract; implementation correction deferred | `GRID-REQ-02` through `GRID-REQ-05`; the current companion scenario differs from the approved two-user CACER scenario |

### Exact targeted diagnostic command and observed output

Command, run from the repository root:

```powershell
@'
import pickle
from pathlib import Path
import yaml
from src.Functions_Grid_Simulator_2 import load_configuration, load_time_series, preprocess_profiles
from src.Functions_Grid_Simulator_1 import load_network

config = load_configuration()
network = load_network('example')
data = load_time_series(config)
df_p, df_q = preprocess_profiles(config, network, data)
result_path = Path(config['foldername_result_PF']) / 'example_case.pkl'
with result_path.open('rb') as handle:
    results = pickle.load(handle)
print('config_start=', config['start_date'])
print('network_tables=', len(network.bus), len(network.ext_grid), len(network.trafo), len(network.line), len(network.load), len(network.gen))
print('profile_shape=', data.shape, 'index=', data.index[0], data.index[-1], 'freq_hours=', (data.index[1]-data.index[0]).total_seconds()/3600)
print('mapped_shapes=', df_p.shape, df_q.shape, 'p_range_mw=', float(df_p.to_numpy().min()), float(df_p.to_numpy().max()))
print('result_keys=', len(results), sorted(results.keys()))
print('result_shape=', results['busVoltageTime'].shape, 'nonconverged_inferred_zero_rows=', int((results['busVoltageTime'].sum(axis=1)==0).sum()))
'@ | .venv\Scripts\python.exe -
```

Observed:

```text
config_start= 2026-01-01
network_tables= 56 1 1 52 59 0
profile_shape= (8760, 59) index= 2026-01-01 00:00:00 2026-12-31 23:00:00 freq_hours= 1.0
mapped_shapes= (59, 8760) (59, 8760) p_range_mw= -0.008393725274725275 0.0026658681318681315
result_keys= 16 ['busActivePowerTime', 'busReactivePowerTime', 'busVoltageTime', 'extgridActivePowerTime', 'extgridReactivePowerTime', 'lineActiveLossesTime', 'lineActivePowerTimeFrom', 'lineActivePowerTimeTo', 'lineLoadingTime', 'lineReactiveLossesTime', 'lineReactivePowerTimeFrom', 'lineReactivePowerTimeTo', 'loadPowerTime', 'trafoActiveLossesTime', 'trafoLoadingTime', 'trafoReactiveLossesTime']
result_shape= (8760, 56) nonconverged_inferred_zero_rows= 0
```

The diagnostic loaded the already generated baseline artifacts and exercised the active profile-loading and preprocessing functions; it did not rerun the annual power flow.

## 7. Input Data Register (Step 2 scope)

| ID | Input | Repository path / producer | Structure | Units / resolution | Transformation and destination | Provenance / uncertainty |
|---|---|---|---|---|---|---|
| `GRID-IN-01` | Example network topology and static element parameters | `files\grid\0. input_data\example_network.xlsx` | Excel sheets `bus`, `ext_grid`, `branch(trafo)`, `branch(line)`, `switch`, `load`, optional generator sheets | Electrical element parameters; pandapower tables use kV, MW/Mvar, p.u., kA, and percentages as applicable | `Functions_Grid_Simulator_1.py` creates the in-memory network and saves `example.p` | Repository input location is known; original network-data provenance is not established in Step 2 |
| `GRID-IN-02` | User/POD net exchange profile | Produced by ENERGY and persisted at `files\energy\user_type_energy_exchange.csv` | Datetime-indexed CSV with POD columns | Timestep energy in `kWh` under `GRID-REQ-01`; baseline consumed at hourly resolution; sign/net-exchange interpretation remains under `INT-07` review | Read, annual-window selected, resampled, mapped by POD, converted to MW/Mvar, and assigned to loads | Producer semantics and scenario identity require ENERGY-GRID verification |
| `GRID-IN-03` | Runtime configuration | `config.yml` | YAML mapping | `start_date=2026-01-01`, default `delta_t=15Min`, grid file/result directories, source filenames | `load_configuration()` controls file selection and result location; active grid profile uses fixed default `"1H"` in `load_flow_simulator()` | `GRID-REQ-06` requires `delta_t` to control execution unless a pandapower constraint is independently verified |

### Recommended scenario-consistency contract for later debugging

The duplicate scenario problem should be addressed by separating canonical CACER information from GRID-specific information:

1. The CACER user input remains the single source of truth for user/POD identity and user energy configuration.
2. The grid input supplies only network-specific information: topology, electrical parameters, bus/load locations, and a mapping from each network load to a canonical CACER POD identifier. It must not independently redefine PV, LOAD, HVAC, BESS, or exchange inputs.
3. Before power flow, a validator compares the canonical CACER POD set with the grid mapping. It rejects missing, extra, duplicated, or unmapped PODs and reports the exact identifiers.
4. The ENERGY exchange output should carry or be accompanied by a run manifest identifying at minimum the CACER input revision/hash, configuration revision/hash, simulated period, `delta_t`, ordered timestamp coverage, and POD set. GRID validates this manifest against the active CACER/grid inputs before consuming the profile.
5. GRID then consumes the already-produced exchange profile without invoking upstream model calculations. The boundary validator checks units (`kWh` per timestep), sign convention, timestamp completeness, and POD-column mapping before conversion to pandapower MW/Mvar.

This is a recommended future debugging/testing contract, not an implemented or approved design. The precise storage format for the manifest and whether the grid mapping must equal the full CACER POD set or an explicitly declared subset require a later human decision. Under the current researcher requirement, exact scenario equality is the default recommendation.

## 8. Unresolved paths and interface questions

1. `INT-07`: `GRID-REQ-01` resolves the exchanged quantity as timestep energy in `kWh`, never power. Step 5 traces the exported quantity as `Eprel - Eimm`: positive values are net withdrawal and negative values are net injection, directly compatible with pandapower's consumer-convention load after conversion. Step 6 and the centralized interface review must verify that the active producer-consumer boundary preserves this code-traceable convention for representative withdrawal and injection cases.
2. `INT-12`: The companion 59-POD path is runtime-confirmed but violates `GRID-REQ-02` through `GRID-REQ-05`: GRID must instead use the active CACER scenario, fail on inconsistency, consume existing upstream outputs, and preserve their semantics. This is the primary later debugging/integration requirement.
3. Missing PODs are warned but not rejected. Step 6 must establish the current runtime effect; debugging must implement fail-fast scenario consistency, and testing must cover missing, extra, duplicate, reordered, and mismatched PODs.
4. Non-convergence increments a counter and leaves preallocated zero rows, so persisted results do not distinguish failure from genuine zero results. Step 6 must determine the observed downstream effect; debugging/testing must ensure failed solves remain distinguishable from genuine zero results.
5. The annual grid path uses `resample_interval="1H"` regardless of configured `delta_t`. Step 5 verified that pandapower 3.3.2 and the existing GRID path execute 15-minute inputs, so no dependency exception applies: `GRID-REQ-06` requires `config.yml:delta_t` to control GRID. Debugging must propagate it and testing must verify complete representative execution, timestamp coverage, convergence, extrema, energy preservation, and result schema.
6. The fully commented older `load_flow_simulator()` is a Step 3 decluttering candidate. Its external/dynamic references and any uniquely required behavior must be checked before a `REMOVE` classification.
7. `preliminar_check_hc_analysis_TS()` is a preliminary hosting-capacity-style screening utility. It expects a nested result structure by month and day type and combines three checks:
   - `SSVV_check()` tests bus voltage against 0.90-1.10 p.u. using a 95%-of-interval threshold.
   - `RVC_check()` tests relative consecutive voltage increases against 5%.
   - `thermal_limits_check()` tests line and transformer loading against 100%.
   The active annual solver returns one flat dictionary of annual DataFrames, not the nested month/day-type structure expected by this utility, and no active notebook caller was found. Each helper returns from inside its first-column loop, so only the first column is evaluated by the current implementation. In Step 5, the responsible GRID researcher excluded hosting-capacity screening from the minimum CACER baseline because a proper study would require a separately specified and scientifically complete feature. The current wrapper/check group is therefore a later removal candidate; this decision does not apply to general voltage/thermal reporting.
8. GRID plotting and post-processing helpers remain in scope for subsequent GRID audit steps. Potential overlap with the REPORT section must be consolidated during Steps 9-10 rather than resolved or removed in Step 2.

## 9. Step 3 Decluttering Candidate Register

The register is diagnostic only. `REMOVE` identifies a later removal candidate, not an authorized deletion. `PRESERVE` identifies required or meaningful functionality that must remain available. `INVESTIGATE` identifies uncertain reachability, baseline relevance, or scientific meaning requiring a human decision or centralized review.

The expected upstream contract used below comes from the approved LOAD map: LOAD produces timestamped timestep-energy profiles, with `kWh/15min` at quarter-hourly resolution and `kWh` at hourly resolution; zero is valid consumption, while missing values and absent expected timestamps require explicit handling (`audit/load/functional-map.md`, `LOAD-DATA-05`–`LOAD-DATA-07`, `LOAD-REQ-10`–`LOAD-REQ-12`). GRID candidates must not replace that contract with a power-valued or regenerated upstream input.

| ID | Candidate and location | Evidence and classification | Dependencies, risks, and required verification |
|---|---|---|---|
| `GRID-D01` | Fully commented legacy `load_flow_simulator()` block in `src/Functions_Grid_Simulator_2.py:186-425` | `REMOVE` candidate. The block contains no executable function; the active implementation is the modular path `load_time_series()`/`preprocess_profiles()`/`run_time_series_pf()`/`load_flow_simulator()` at `src/Functions_Grid_Simulator_2.py:446-917`. The notebook calls only the active entry point (`4. Tutorial_power_flow_simulator.ipynb` cells invoking `load_flow_simulator()`). | Confirm no external copy-and-paste or documentation workflow depends on the historical block. Remove only the commented block later; preserve the active result schema and rerun the annual grid baseline (`RUN-09`) with 8,760 rows and the 16 persisted result tables. |
| `GRID-D02` | Companion-scenario upstream regeneration in `initialize_load_flow_simulator()` at `src/Functions_Grid_Simulator_2.py:923-1005` | `INVESTIGATE`. The function is active and used by the baseline, but it regenerates calendar, LOAD, PV/ENERGY, and exchange outputs after temporarily replacing the CACER workbook. This conflicts with `GRID-REQ-02` and `GRID-REQ-04`, which require the canonical CACER scenario and existing LOAD/ENERGY outputs. | Do not remove until the ENERGY-GRID handoff replacement is approved. Preserve the LOAD output structure and timestep-energy semantics, validate POD/timestamp/unit/sign consistency, and verify that GRID consumes the existing exchange profile without rerunning upstream models. Risk: removing it now would eliminate the only current route to the companion 59-POD baseline. |
| `GRID-D03` | Uncalled voltage-regulating generator branch `create_gens()` at `src/Functions_Grid_Simulator_1.py:438-486` | `REMOVE` candidate. The responsible researcher confirmed that this branch is outside the minimum complete CACER baseline. Repository AST inspection found zero calls; `create_network()` does not invoke it. It creates pandapower `gen` elements with specified active power and voltage setpoint, unlike the active optional `sgen` path, and is not required by the canonical ENERGY exchange-profile workflow. | Remove only in a later decluttering change. Preserve `create_static_gens()` while `GRID-D09` remains open. Verify both GRID module imports, configured network construction, the annual grid notebook, and the 8,760-timestep baseline after removal. |
| `GRID-D04` | Uncalled storage branch `create_storages()` and `plot_storages_in_net()` at `src/Functions_Grid_Simulator_1.py:520-592` | `REMOVE` candidate. The responsible researcher confirmed that the minimum complete CACER baseline does not require these helpers. Repository search found no caller, and the example workbook has no `storage` sheet (`['categories', 'load', 'bus', 'ext_grid', 'branch(line)', 'branch(trafo)', 'switch']`). This is an optional grid-storage mode, not the upstream CACER BESS path. | Later removal must not remove or confuse the ENERGY-owned CACER BESS behavior. Verify both GRID module imports, configured network construction, the annual grid notebook, and the 8,760-timestep baseline after removal. |
| `GRID-D05` | Exploratory standard-grid widget `select_and_load_grid()` and its `pandapower.networks` import at `src/Functions_Grid_Simulator_1.py:1665-1777` and `:3` | `REMOVE` candidate. The responsible researcher confirmed that this exploratory utility is outside the minimum complete CACER baseline. No repository notebook or Python caller was found; it loads unrelated IEEE/CIGRE grids rather than the configured CACER Excel network. | Remove only in a later decluttering change. Verify that configured CACER network construction, wildcard notebook imports, plotting calls, and annual power-flow execution remain unchanged. |
| `GRID-D06` | General voltage and thermal violation reporting: `bus_voltage_violations_analysis()`, `line_loading_issue_analysis()`, and `trafo_loading_issue_analysis()` at `src/Functions_Grid_Simulator_2.py:18-81` | `PRESERVE`. In Step 5, the responsible GRID researcher approved scenario-defined technical limits without a regulatory-compliance claim: per-bus bounds and equipment ratings come from the user network, while reporting policy/global warning margins belong in `config.yml`. The current hardcoded 0.95/1.05 values match only the baseline workbook; `>100%` is coherent with validated asset ratings. | Step 6 verifies multi-element/no-violation behavior. Debugging makes reporting read scenario values, corrects the baseline transformer from the erroneously modeled 630 MVA to the confirmed 630 kVA (0.63 MVA), and configures any global margin. Testing covers alternate limits, exact rating boundaries, and corrected transformer loading. |
| `GRID-D07` | Uncalled GRID plotting/result-analysis helpers, including `plot_network_with_results()`, `result_analysis()`, voltage/overload plots, and map helpers in `src/Functions_Grid_Simulator_1.py:649-1653` | `PRESERVE` pending centralized review. Repository search found no active caller for most helpers, but the approved GRID scope explicitly includes plotting/post-processing and `plot_network()`/`plot_network_vlevel()` are called by the grid notebook (`4. Tutorial_power_flow_simulator.ipynb`). | Reconcile ownership and overlap with REPORT in Steps 9-10. Preserve notebook-used plotting and persisted result consumers; only classify individual unused helpers after checking report, external, and alternate-mode dependencies. |
| `GRID-D08` | Apparent unused imports `io` in `src/Functions_Grid_Simulator_2.py:4` and `os` in `src/Functions_Grid_Simulator_1.py:17` | `REMOVE` candidate for later cleanup. Direct symbol search found no executable use; the import smoke test and annual baseline are the required preservation checks. | Apply only as a language/decluttering change, not with solver changes. Verify both module imports, wildcard notebook imports, network construction, and annual power-flow execution after removal. |
| `GRID-D09` | Active optional static-generator branch `create_static_gens()` at `src/Functions_Grid_Simulator_1.py:395-436`, invoked by `create_network(..., flag_gen=True)` at `:63-64` | `INVESTIGATE`. It creates fixed-injection pandapower `sgen` elements and is functionally distinct from `create_gens()`. The minimum baseline uses `flag_gen=False`, while CACER production is already represented upstream in the ENERGY exchange profile; enabling both representations may double-count generation. The current result builder exports `network.gen` results but has no corresponding `network.sgen` result table, so this optional mode is incompletely integrated. | Decide whether explicit network-side static generation is a supported alternative or whether all production must remain represented through the canonical ENERGY exchange profile. Until that decision, preserve the function. If retained, define time-series input, reactive-power semantics, double-counting prevention, and `sgen` result persistence; if removed later, verify that negative-load/net-exchange generation remains correct. |
| `GRID-D10` | Preliminary hosting-capacity screening: `preliminar_check_hc_analysis_TS()`, `SSVV_check()`, `RVC_check()`, `thermal_limits_check()`, and `check_overloading()` at `src/Functions_Grid_Simulator_2.py:84-184` | `REMOVE` candidate. On 2026-12-23, the responsible GRID researcher excluded hosting-capacity screening from the minimum CACER baseline. The current code has no notebook caller, expects a nested result structure incompatible with the active annual solver, returns from inside first-column loops, and lacks approved scientific criteria. A future proper hosting-capacity study would be a separately specified feature rather than a reason to retain this incomplete implementation. | Remove only during an authorized decluttering phase after checking external/dynamic callers. Preserve `GRID-D06` general bus-voltage, line-loading, and transformer-loading reporting. Verify both GRID module imports, annual result production, and the retained general violation-reporting helpers after removal. |

### Step 3 reachability diagnostic

Command executed from the repository root:

```powershell
@'
import ast
from pathlib import Path
from openpyxl import load_workbook

root = Path('.')
paths = [root / 'src' / 'Functions_Grid_Simulator_1.py', root / 'src' / 'Functions_Grid_Simulator_2.py']
symbols = [
    'create_gens', 'create_storages', 'plot_gens_in_net', 'plot_storages_in_net',
    'plot_loads_in_net', 'plot_network_with_results', 'result_analysis',
    'voltage_check', 'voltage_analysis', 'plot_voltage_analysis',
    'plot_line_overloaded', 'plot_trafo_overloaded', 'select_and_load_grid',
    'preliminar_check_hc_analysis_TS', 'bus_voltage_violations_analysis',
    'line_loading_issue_analysis', 'trafo_loading_issue_analysis'
]
for path in paths:
    tree = ast.parse(path.read_text(encoding='utf-8'))
    calls = {name: 0 for name in symbols}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            target = node.func.id if isinstance(node.func, ast.Name) else None
            if target in calls:
                calls[target] += 1
    print(path)
    for name in symbols:
        if any(isinstance(n, ast.FunctionDef) and n.name == name for n in tree.body):
            print(f'{name}_calls_in_grid_source={calls[name]}')

workbook = load_workbook(root / 'files' / 'grid' / '0. input_data' / 'example_network.xlsx', read_only=True)
print('example_network_sheets=', workbook.sheetnames)
'@ | .venv\Scripts\python.exe -
```

Observed output:

```text
src\Functions_Grid_Simulator_1.py
create_gens_calls_in_grid_source=0
create_storages_calls_in_grid_source=0
plot_gens_in_net_calls_in_grid_source=0
plot_storages_in_net_calls_in_grid_source=0
plot_loads_in_net_calls_in_grid_source=0
plot_network_with_results_calls_in_grid_source=0
result_analysis_calls_in_grid_source=0
voltage_check_calls_in_grid_source=1
voltage_analysis_calls_in_grid_source=0
plot_voltage_analysis_calls_in_grid_source=0
plot_line_overloaded_calls_in_grid_source=0
plot_trafo_overloaded_calls_in_grid_source=0
select_and_load_grid_calls_in_grid_source=0
src\Functions_Grid_Simulator_2.py
preliminar_check_hc_analysis_TS_calls_in_grid_source=0
bus_voltage_violations_analysis_calls_in_grid_source=0
line_loading_issue_analysis_calls_in_grid_source=0
trafo_loading_issue_analysis_calls_in_grid_source=0
example_network_sheets= ['categories', 'load', 'bus', 'ext_grid', 'branch(line)', 'branch(trafo)', 'switch']
```

This is static reachability evidence only. It does not exclude external callers, dynamic notebook use, or a supported future grid mode; those uncertainties are preserved in the classifications above. The existing runtime baseline remains the preservation oracle, not evidence that every helper is required.

## 10. Step 2 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Trace relevant entry points to section entry functions and downstream consumers | PASS | Notebook sequence and active functions mapped above; baseline `RUN-09` confirms annual execution |
| Map internal call sequence, callers, callees, and configuration branches | PASS | Active call graph and initialization sequence above; optional generators and fixed hourly resampling identified |
| Build useful internal/inter-module call graph and distinguish static/runtime paths | PASS | Active path separated from wildcard-import static edges, plotting utilities, and commented legacy solver |
| Identify alternative implementations, provider selection, callbacks, and dynamic dispatch | PASS | Optional static-generator branch, optional resampling interval, wildcard imported upstream helpers, and commented legacy implementation recorded |
| Identify loops, repeated/timestep execution, and unresolved reachability | PASS | Annual loop, first-run/recycle branch, per-timestep exception path, and unresolved negative-input paths recorded |
| Trace main inputs to upstream producers and outputs to downstream consumers | PASS | ENERGY initialization -> exchange CSV -> GRID preprocessing -> pandapower results -> pickle/plot/report consumers |
| Record data structures, transformations, units, and time conventions | PASS | `GRID-REQ-01` confirms timestep energy in `kWh`; conversion map records the transformation to MW/Mvar; sign and scenario identity remain open |
| Identify shared-state mutations | PASS | Network load p/q tables mutate each timestep; initialization temporarily mutates/restores the CACER workbook; result buffers mutate in place |
| Compare exchanges with preliminary interface contracts | ISSUE / OPEN | `GRID-REQ-01` resolves the input quantity/unit. The companion 59-POD rerun is confirmed inconsistent with `GRID-REQ-02` through `GRID-REQ-05` (`ISSUE` for later debugging); the exact sign/net-exchange contract and final consistency-manifest design remain `OPEN`. |

## Step 2 handoff and exit gate

**Confirmed status: CONDITIONALLY COMPLETE.** GRID researcher Giulia Giacomini confirmed this Step 2 gate status on 2026-12-23. The required GRID functional map is complete for the active baseline path, and the main in-scope calls and data exchanges are traceable with runtime evidence. `GRID-REQ-01` resolves the energy quantity/unit. The condition remains because the current companion-scenario rerun is inconsistent with confirmed requirements, the sign/net-exchange contract is not yet jointly verified, and negative-input/non-convergence paths require targeted later checks. This gate decision does not authorize a source change or a later audit step.

Required human decisions in later authorized work: confirm the exchange sign/net quantity; approve the exact scenario-consistency contract and manifest representation; determine whether GRID may ever consume an explicitly declared CACER user subset; and confirm `delta_t` behavior after checking pandapower constraints. Recommended next step is the next separately authorized audit step for GRID; Step 2 itself stops here.

## 11. Step 3 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Identify apparently unused functions, classes, scripts, imports, parameters, and intermediate results | PASS | `GRID-D01`, `GRID-D03`, and `GRID-D08` identify the fully commented legacy solver, unused voltage-regulating generator branch, and unused imports; `GRID-D04`–`GRID-D07` record other optional or uncalled functionality, while `GRID-D09` separates the actively wired static-generator alternative for further investigation. |
| Check potential dynamic, test, external, and alternate-mode references before declaring a component unused | PASS | Repository-wide notebook/source search and the AST diagnostic were performed; external/public-surface uncertainty remains explicitly classified as `INVESTIGATE` where relevant. |
| Identify legacy/superseded implementations and multiple implementations; assess whether they are scientifically equivalent | PASS | The commented solver is superseded by the active modular path. `create_gens()` and `create_static_gens()` are documented as non-equivalent: the former is a later removal candidate, while the latter remains `INVESTIGATE` because it is actively wired as an optional fixed-injection mode. |
| Identify optional, experimental, incomplete, or out-of-baseline features and confirm baseline relevance | PASS | Companion upstream regeneration, optional generator/storage modes, exploratory standard-grid widget, and post-processing overlap are classified with baseline and ownership implications. General violation reporting (`GRID-D06`) is separated from preliminary hosting-capacity screening (`GRID-D10`) so their value can be assessed independently. |
| Identify removal dependencies, risks, and checks needed to protect required behavior | PASS | Every candidate records prerequisites and preservation checks, including LOAD's timestep-energy output contract and the annual `RUN-09` grid result schema. |

## 12. Step 3 handoff and exit gate

**Confirmed status: CONDITIONALLY COMPLETE — confirmed by responsible GRID researcher Giulia Giacomini on 2026-12-23.** The required GRID Step 3 decluttering register is complete at analyzed HEAD `8215ed8207fd88bcee14a6284e111112fb4509b1`, with evidence-backed `REMOVE` candidates for the fully commented legacy solver, unused voltage-regulating generator branch, unused imports, grid-storage helpers, and the exploratory standard-grid widget, plus explicit `PRESERVE`/`INVESTIGATE` classifications for the remaining uncertain alternatives and post-processing. No source code was modified and no deletion is authorized.

The condition is the unresolved decision for general violation reporting (`GRID-D06`), post-processing ownership (`GRID-D07`), the optional static-generator path (`GRID-D09`), and hosting-capacity screening (`GRID-D10`), plus the required ENERGY-GRID replacement decision before `GRID-D02` can be suspended or removed. `GRID-D03`, `GRID-D04`, and `GRID-D05` are classified as later removal candidates by researcher decision; their classification does not authorize source deletion.

Recommended next action, only after gate confirmation, is to scope separately authorized decluttering work for `GRID-D01`, `GRID-D03`, `GRID-D04`, `GRID-D05`, and `GRID-D08`, while routing `GRID-D02`, `GRID-D09`, and the interface-dependent candidates to the coordinated ENERGY-GRID review. Do not advance automatically to another audit step.

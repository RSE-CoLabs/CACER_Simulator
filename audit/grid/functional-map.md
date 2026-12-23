# GRID Functional Map

| Field | Value |
|---|---|
| Section / scope | `GRID` - network construction, exchange-profile conversion, pandapower time-series power flow, violation helpers, and grid result persistence |
| Audit step(s) | Step 2: Execution and Data Flow Reconstruction |
| Owner / reviewer | Giulia (assigned GRID researcher); ENERGY owner and audit coordinator required for `INT-07`/`INT-12` interface review |
| Source baseline | Approved Step 1 reference commit `d3df39947264eabfadfe27d39160a7741dcabf62`; analyzed HEAD `d2ee28880ba9c3362ef4ac3c1c8f6bfb3dbda44f`; no GRID source/config/notebook differences between these revisions |
| Environment | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; approved `config.yml`; `files\grid\0. input_data\example_network.xlsx`; generated `user_type_energy_exchange.csv` and `example_case.pkl` |
| Artifact status | Reviewed by GRID researcher Giulia Giacomini; Step 2 conditionally complete |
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
| `GRID-REQ-05` | The same user-energy semantics must be preserved at the ENERGY-to-GRID boundary. | The active GRID conversion is traceable, but sign/net-exchange interpretation and scenario identity are not yet independently verified. | Verify producer and consumer sign conventions, POD identity, time index, and missing-data behavior jointly with ENERGY. |
| `GRID-REQ-06` | `config.yml:delta_t` should control GRID execution unless a verified pandapower limitation requires a different interval. | `load_flow_simulator()` currently accepts the default `"1H"` from `load_time_series()` regardless of configured `delta_t`. | Investigate pandapower requirements, then correct and test timestep propagation during later debugging/testing. |
| `GRID-REQ-07` | Continue auditing GRID plotting and post-processing functions; reconcile their ownership and overlap with REPORT during centralized Steps 9-10. | These functions are present in the GRID modules but are mostly outside the demonstrated annual solver path. | Preserve them during section audit unless later evidence supports another classification; carry the overlap to centralized review. |

Included modes:

- Network construction from the configured Excel workbook, with optional static generators (`create_network(..., flag_gen=False)` in the baseline).
- Hourly power-flow simulation over the configured annual window; `load_time_series()` accepts another resampling interval as an alternative.
- Persisted network pickle and result pickle outputs.
- Plotting and post-processing/violation helpers as downstream utilities, not part of the core solver loop.

The older `load_flow_simulator()` implementation retained as a fully commented block in `Functions_Grid_Simulator_2.py` is not an active implementation. The active solver is the later modular path beginning at `load_flow_simulator()` (lines 879-917).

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

1. `INT-07`: `GRID-REQ-01` resolves the exchanged quantity as timestep energy in `kWh`, never power. ENERGY and GRID must still jointly confirm whether the CSV is net exchange or another quantity and confirm its sign convention before the GRID conversion can be fully verified.
2. `INT-12`: The companion 59-POD path is runtime-confirmed but violates `GRID-REQ-02` through `GRID-REQ-05`: GRID must instead use the active CACER scenario, fail on inconsistency, consume existing upstream outputs, and preserve their semantics. This is the primary later debugging/integration requirement.
3. Missing PODs are warned but not rejected. A targeted runtime check during decluttering must establish current behavior; later debugging should align it with the fail-fast scenario-consistency requirement.
4. Non-convergence increments a counter and leaves preallocated zero rows, so persisted results do not distinguish failure from genuine zero results. A targeted runtime check during decluttering must determine the observed downstream effect and whether later correction is required.
5. The annual grid path uses `resample_interval="1H"` regardless of configured `delta_t`. `GRID-REQ-06` establishes that `delta_t` should control GRID execution unless a pandapower limitation is verified; debugging and testing must investigate and enforce the resulting contract.
6. The fully commented older `load_flow_simulator()` is a Step 3 decluttering candidate. Its external/dynamic references and any uniquely required behavior must be checked before a `REMOVE` classification.
7. `preliminar_check_hc_analysis_TS()` is a preliminary hosting-capacity-style screening utility. It expects a nested result structure by month and day type and combines three checks:
   - `SSVV_check()` tests bus voltage against 0.90-1.10 p.u. using a 95%-of-interval threshold.
   - `RVC_check()` tests relative consecutive voltage increases against 5%.
   - `thermal_limits_check()` tests line and transformer loading against 100%.
   The active annual solver returns one flat dictionary of annual DataFrames, not the nested month/day-type structure expected by this utility, and no active notebook caller was found. Each helper returns from inside its first-column loop, so only the first column is evaluated by the current implementation. Its scientific thresholds, intended hosting-capacity role, input producer, and implementation correctness require later GRID scientific/functional audit; it is not yet a removal candidate.
8. GRID plotting and post-processing helpers remain in scope for subsequent GRID audit steps. Potential overlap with the REPORT section must be consolidated during Steps 9-10 rather than resolved or removed in Step 2.

## 9. Step 2 checklist status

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

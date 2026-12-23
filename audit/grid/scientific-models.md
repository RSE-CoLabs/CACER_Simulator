# GRID Scientific Model Specification

| Field | Value |
|---|---|
| Section / scope | `GRID` - network construction, exchange-profile conversion, AC power flow, violation helpers, and result persistence |
| Audit step(s) | Steps 4–5: Scientific and Mathematical Model Reconstruction; Scientific Model and Input Data Assessment |
| Owner / reviewer | Giulia Giacomini; ENERGY owner and audit coordinator required for `INT-07`/`INT-12` |
| Source baseline | Git commit `40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9`; current local changes are limited to GRID audit artifacts |
| Environment | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; `config.yml`; `files\grid\0. input_data\example_network.xlsx`; generated annual grid artifacts |
| Artifact status | Reviewed by responsible GRID researcher Giulia Giacomini; Step 5 gate confirmed `COMPLETE` on 2026-12-23 |
| Last updated | 2026-12-23 |

This specification reconstructs the calculations implemented by the active
GRID path. Execution-flow ownership remains in the
[GRID functional map](functional-map.md). The reconstruction distinguishes
researcher-confirmed requirements from code observations; it does not
authorize source changes.

## 1. Model inventory and boundaries

| ID | Model | Purpose | Main implementation |
|---|---|---|---|
| `GRID-M01` | Static network construction | Convert the Excel topology and element parameters into a pandapower network | `create_network()`, `create_buses()`, `create_ext_grid()`, `create_trafos()`, `create_lines()`, `create_switch()`, `create_loads()` in `src/Functions_Grid_Simulator_1.py` |
| `GRID-M02` | Exchange-profile and reactive-power conversion | Map POD exchange energy to network loads and convert energy per timestep to pandapower active/reactive power | `load_time_series()` and `preprocess_profiles()` in `src/Functions_Grid_Simulator_2.py` |
| `GRID-M03` | Sequential AC power flow | Solve the network for each resampled timestamp and retain electrical results | `run_single_power_flow()`, `run_time_series_pf()`, `store_timestep_results()`, and `build_result_dataframes()` |
| `GRID-M04` | General voltage/thermal reporting | Screen saved voltage and loading series against scenario-defined limits | Retained `bus_voltage_violations_analysis()`, `line_loading_issue_analysis()`, and `trafo_loading_issue_analysis()`; hardcoded limits require later debugging |

The approved historical baseline uses a companion 59-POD network scenario.
The active GRID path is downstream of an ENERGY exchange CSV, but
`initialize_load_flow_simulator()` currently regenerates upstream scenario
data. The exchange sign algebra is resolved as positive withdrawal and
negative injection; its active producer-consumer trace remains assigned to
`INT-07`. Exact canonical scenario identity remains open under `INT-12` for
later interface review, debugging, and testing.

## 2. `GRID-M01`: static network construction

### 2.1 Network elements and parameters

`create_network()` creates an empty pandapower network and sequentially adds
buses, an external grid, transformers, lines, bus switches, and PQ loads. The
Excel workbook is therefore a parameter source, not a time-varying model.

The implemented element relationships are:

* A bus has nominal voltage $V_{n,i}$ in kV, geodata, and voltage bounds
  $V_{i,\min}$, $V_{i,\max}$ in p.u. (`create_buses()`).
* A transformer connects a high-voltage bus $h$ to a low-voltage bus $l$
  with rated apparent power $S_n$, relative short-circuit voltage
  $v_k$, real relative impedance $v_{kr}=v_k\,pf_{sc}$, iron loss
  $p_{fe}$, and no-load current $i_0$
  (`create_trafos()`). The tap side is fixed to `"lv"`; tap positions and
  limits are not imported.
* A non-zero-impedance line $l$ is created with length $1\,km$,
  $r_l\,[\Omega/km]$, $x_l\,[\Omega/km]$, zero capacitance, and the
  workbook current rate. Its thermal screening threshold is separately set
  by `max_loading_percent=60` during construction
  (`create_lines()`).
* A load $j$ is attached to a named bus and receives $p_j$ from the
  workbook. Its reactive value is calculated from the power factor as
  $q_j=p_j\tan(\arccos(pf_j))$ (`create_loads()`).
* A `"-"` power-factor value is replaced by $pf_j=1$, so $q_j=0$.
  `create_static_gens()` is optional and creates positive active-power
  `sgen` elements; it is not enabled by the approved baseline.

The network topology and electrical parameter provenance is the repository
workbook `files\grid\0. input_data\example_network.xlsx`; its original
engineering/data source is not documented in the inspected artifacts.

## 3. `GRID-M02`: profile mapping and power conversion

### 3.1 Time aggregation

`load_time_series()` parses the CSV `datetime`, selects the calendar interval
from January 1 00:00 through December 31 23:45 of the configured year, and
resamples with `sum()` when `resample_interval` is not `None`. For an input
energy value $E_{j,k}$ in kWh during source interval $k$, the resampled
interval energy is:

$$
E_{j,t}=\sum_{k\in t}E_{j,k}.
$$

The active solver calls `load_time_series(config)` with the fixed default
`"1H"`; it does not pass `config["delta_t"]`.

### 3.2 POD-to-load mapping

`preprocess_profiles()` joins the workbook rows
`(name,id_pod,power factor)` to the transposed CSV by `id_pod`, then reindexes
rows to `network.load["name"]`. The resulting matrix is $E_{j,t}$, where
the row $j$ is a network load and the column $t$ is a resampled timestamp.
Missing PODs are printed as warnings before the inner join; absent mapped loads
can consequently become `NaN` after network-name reindexing. No explicit
missing-value validation is performed.

### 3.3 Active and reactive power

Let $\Delta t$ be the actual spacing between the first two resampled
timestamps in minutes. The code converts timestep energy to pandapower power:

$$
P_{j,t}^{MW}
=\frac{E_{j,t}^{kWh}}{\Delta t/60}\frac{1}{1000}
=\frac{E_{j,t}^{kWh}}{1000\,\Delta t_h}.
$$

For each load, the power factor is replaced by 1 for `"-"` or missing values
and clipped to $[0.01,1]$. With
$\phi_j=\arccos(pf_j)$, the reactive input is:

$$
Q_{j,t}^{Mvar}=P_{j,t}^{MW}\tan(\phi_j).
$$

This preserves the sign of $P$ in $Q$: a negative exchange produces a
negative reactive value under the same positive-$Q$ load convention. The
physical interpretation of the CSV sign and whether it is net exchange,
withdrawal, or injection is unresolved at `INT-07`.

## 4. `GRID-M03`: sequential AC power flow

For every timestamp $t$, `run_single_power_flow()` assigns
$P_{j,t}^{MW}$ and $Q_{j,t}^{Mvar}$ to the network loads and calls
`pandapower.runpp()` with:

* Newton-Raphson algorithm (`algorithm="nr"`);
* flat initialization for the first successful solve and prior-result
  initialization thereafter;
* tolerance $10^{-6}\,MVA$, maximum 20 iterations, and `numba=False`;
* recycle of transformer, generator, bus PQ, and Y-bus data after the first
  successful solve.

At the mathematical level, pandapower solves the AC nodal balance for the
unknown voltage magnitudes and angles:

$$
\mathbf{F}(\boldsymbol{\theta},\mathbf{V})
=
\begin{bmatrix}
\mathbf{P}^{specified}-\mathbf{P}^{calculated}\\
\mathbf{Q}^{specified}-\mathbf{Q}^{calculated}
\end{bmatrix}
=\mathbf{0},
$$

using Newton updates
$\mathbf{J}\Delta\mathbf{x}=-\mathbf{F}$. The exact internal admittance
assembly and bus treatment are delegated to the installed pandapower version;
the repository does not implement those equations independently. A failed
`LoadflowNotConverged` solve increments a counter and leaves its preallocated
result row at zero; it is not retried and no explicit missing-result marker is
stored.

Successful results are copied from pandapower result tables. Stored quantities
are external-grid $P/Q$, bus voltage $V$ in p.u. and bus $P/Q$, line
loading and end flows/losses, transformer loading/losses, load $P$, and
optional generator $P$. The result index is the resampled timestamp index.

## 5. `GRID-M04`: violation and post-processing relationships

The direct issue helpers use these implemented predicates:

* A bus is reported when any $V_{i,t}<0.95$ or $V_{i,t}>1.05$ p.u.
* A line or transformer is reported when any loading exceeds $100\%$.
The separate `SSVV_check()`, `RVC_check()`, `thermal_limits_check()`, and
`preliminar_check_hc_analysis_TS()` group is excluded from the minimum baseline
under `GRID-O08` and is a later removal candidate. It expects a nested
month/day-type result structure that is not produced by the active annual
solver, returns during first-element checks, and lacks a complete scientific
hosting-capacity formulation. This decision does not remove the retained
general voltage/thermal reporting functions above.

## 6. Equation-to-code mapping and assumptions

| Relationship | Code mapping | Status |
|---|---|---|
| $E_t=\sum E_k$ | `load_time_series()` resampling | Implemented; missing-data semantics not validated |
| $P^{MW}=E^{kWh}/(1000\Delta t_h)$ | `preprocess_profiles()` | Implemented; baseline uses hourly aggregation |
| $Q=P\tan(\arccos pf)$ | `preprocess_profiles()` and `create_loads()` | Implemented; sign meaning remains open |
| AC nodal balance | `run_single_power_flow()` -> `pandapower.runpp()` | Implemented through dependency; exact solver internals not repository-owned |
| Threshold screening | `bus_voltage_violations_analysis()`, loading helpers, `SSVV_check()`, `RVC_check()` | Implemented; intended standard not established |

Explicit assumptions are: fixed 1 km line length, fixed Newton-Raphson
settings, scalar constant power factors per load, no imported transformer tap
operation, no baseline static generators, and direct use of the exchange CSV
after summation. Inferred assumptions are that the CSV has complete regular
timestamps and that its columns map one-to-one to network loads. These
inferences are not independently established.

## 7. Intended, implemented, and reference comparison

| Topic | Intended requirement / reference | Implemented behavior | Assessment |
|---|---|---|---|
| Quantity at ENERGY-GRID boundary | `GRID-REQ-01`: timestep energy in kWh, never power | Summation followed by conversion to MW | Quantity conversion is code-traceable; producer sign/net semantics remain OPEN under `INT-07` |
| Scenario identity | `GRID-REQ-02`/`GRID-REQ-03`: active CACER scenario and fail-fast mismatch | Initializer derives a separate 59-POD companion scenario; no identity validator | Confirmed requirement/implementation discrepancy already recorded in functional map; correction belongs to later debugging/interface review |
| Upstream reuse | `GRID-REQ-04`: consume existing outputs without rerunning PV, LOAD, HVAC, BESS, exchange | Initializer calls upstream generation and exchange functions | Confirmed orchestration discrepancy; not a mathematical formula defect |
| Timestep control | `GRID-REQ-06`: configured `delta_t` controls GRID | Active solver fixes `"1H"` | Confirmed implementation discrepancy: pandapower 3.3.2 executes 15-minute inputs, so no dependency exception applies; later debugging/testing must propagate and verify `delta_t` |
| Power-flow theory | AC Newton-Raphson load flow | `pandapower.runpp(algorithm="nr")` | Verified correspondence at API level; dependency version/source formulation is not a documented project provenance |
| General violation thresholds | Researcher-approved scenario-defined technical limits; no regulatory-compliance claim | Bus bounds are supplied by the workbook but duplicated as 0.95/1.05 in reporting; line/transformer reporting uses `>100%` of modeled ratings; line construction also hardcodes a separate 60% OPF limit | `GRID-O03` resolved: workbook asset limits/ratings are authoritative for the scenario, while reporting policy/global warning margins belong in `config.yml`. Hardcoded duplicates and the transformer unit discrepancy are later debugging/testing work. |

The pandapower documentation URL embedded in
`4. Tutorial_power_flow_simulator.ipynb` is a **potential reference**, not
documented historical provenance for the repository's model. No original
source for the example network workbook was identified.

## 8. Input Data Register

| ID | Input | Repository source | Quantity / resolution | Transformation | Provenance and suitability |
|---|---|---|---|---|---|
| `GRID-IN-01` | User-supplied network topology and element parameters | Baseline template `files\grid\0. input_data\example_network.xlsx`; loaded by `create_buses()`, `create_ext_grid()`, `create_trafos()`, `create_lines()`, `create_switch()`, and `create_loads()` (`src/Functions_Grid_Simulator_1.py:81-377`) | Static electrical parameters; required sheets `bus`, `ext_grid`, `branch(trafo)`, `branch(line)`, `switch`, and `load`; baseline has 56 buses, 1 transformer, 54 workbook lines, 2 switches, and 59 POD-linked loads | Workbook rows become pandapower network tables; load `id_pod` links the user network to the matching CACER scenario; line/switch handling omits zero-impedance branches represented by bus switches | The workbook is an execution fixture/template, not a representative-network dataset. Its structure is conditionally suitable, but the transformer is currently entered/modelled as 630 MVA while the researcher confirms 630 kVA (0.63 MVA); transformer loading is invalid until corrected. Formal fail-fast validation and negative tests remain required, and engineering correctness of future user parameters remains the user's/data owner's responsibility. |
| `GRID-IN-02` | POD/user exchange profile | ENERGY-produced CSV `files\energy\user_type_energy_exchange.csv`; consumed by `load_time_series()` (`src/Functions_Grid_Simulator_2.py:446-468`) | 35,040 rows, 59 POD columns, regular 15-minute timestamps from `2026-01-01 00:00` through `2026-12-31 23:45`; values are timestep energy in `kWh` under `GRID-REQ-01` | Timestamp selection, hourly sum resampling, POD mapping, and conversion to MW/Mvar in `load_time_series()`/`preprocess_profiles()` (`src/Functions_Grid_Simulator_2.py:470-518`) | Completeness and one-to-one POD overlap passed the targeted inspection. The implemented sign algebra is code-traceable as positive withdrawal and negative injection; runtime producer-consumer boundary verification and canonical scenario identity remain deferred under `GRID-O04`/`GRID-O05`. |
| `GRID-IN-03` | Configuration | `config.yml`; parsed by `load_configuration()` (`src/Functions_Grid_Simulator_2.py:433-444`) | `start_date=2026-01-01`, configured `delta_t=15Min`, network/profile/result paths | Active solver invokes `load_time_series()` with its default `"1H"` rather than propagating `config["delta_t"]` (`src/Functions_Grid_Simulator_2.py:879-917`) | Repository-local configuration is identifiable. The mismatch can discard intra-hour extrema and blocks suitability for claims about the configured 15-minute operating case until the policy is resolved. |

## 10. Step 5 scientific model-quality and input-data assessment

### 10.1 Model-quality assessment

**Strengths supported by evidence**

* The active model has a physically meaningful separation between static network
  parameters, timestep exchange energy, conversion to pandapower power units,
  and AC network solution (`GRID-M01`–`GRID-M03`).
* The exchange conversion is dimensionally coherent when the upstream value is
  timestep energy: hourly or quarter-hourly `kWh` is divided by the actual
  interval in hours and then by 1,000 to obtain MW
  (`src/Functions_Grid_Simulator_2.py:503-507`).
* The baseline input inspection found a complete regular annual profile, no
  duplicate timestamps or NaN profile values, 59 unique load PODs, and exact
  profile/load POD overlap. These findings support data-shape suitability for
  the retained example, not physical validity of the source scenario.
* The AC solver uses a documented Newton-Raphson API call with explicit
  tolerance and iteration settings (`run_single_power_flow()`,
  `src/Functions_Grid_Simulator_2.py:638-695`). This supports reproducible
  numerical execution for the tested baseline.

**Weaknesses and applicability limits**

* The baseline workbook is a test fixture rather than a claim about a
  representative real network. Its schema is usable but rigid: line length is
  fixed to 1 km, capacitance is fixed to zero, transformer tap settings are not
  imported, switches are constructed only as bus-bus switches, and each load
  has one scalar power factor. Users must either supply parameters compatible
  with these semantics or the interface must later be extended and tested.
* The upstream exchange profile contains both positive and negative values
  (81,370 negative cells in the inspected file), while GRID assigns the values
  directly to pandapower loads and derives reactive power with the same sign.
  Without an ENERGY-owned sign definition, voltage, loading, losses, and
  external-grid direction cannot be given a settled physical interpretation.
* The configured operating resolution is 15 minutes, but the active grid path
  aggregates to one hour. Sum aggregation preserves annual energy
  (difference below `3e-11 kWh` in the diagnostic) but can suppress
  intra-hour voltage and thermal extrema. The isolated capability diagnostic
  below shows that pandapower and the existing GRID functions can execute
  15-minute inputs; the remaining issue is policy and propagation, not a
  demonstrated dependency limitation.
* The implemented voltage, rapid-change, and thermal thresholds have no
  single coherent source. For the current fixture, hardcoded 0.95/1.05 voltage
  limits happen to match the workbook and `>100%` loading is coherent with
  pandapower's percentage of modeled asset rating. However, the separate 60%
  line OPF limit is a planning constraint, not the general violation threshold,
  and hardcoded duplicates can diverge for user scenarios. The researcher has
  approved scenario-defined technical limits without a regulatory-compliance
  claim.

**Areas for later improvement, linked to audit records**

| Area | Evidence-linked reason | Later verification/intervention route |
|---|---|---|
| Establish the network-input contract | `GRID-O02`; the baseline workbook is a test template and its structure passes targeted integrity checks, but field semantics and validation rules are not formally exposed to users | Document the required schema and add later fail-fast validation; require the user-supplied network/POD mapping to match the canonical CACER scenario |
| Verify exchange sign and resolve scenario identity | `GRID-O04` sign algebra is code-traceable; `GRID-O05` confirms the companion scenario violates canonical CACER requirements | Verify the sign trace in Step 6/`INT-07`; define and test scenario identity through `INT-12`, debugging, and testing |
| Enforce configured timestep and preserve peaks | `GRID-O06`; pandapower 3.3.2 accepts 15-minute execution and `GRID-REQ-06` requires `config.yml:delta_t`, while the active solver still defaults to `1H` | Propagate the configured interval during debugging and verify the complete representative run during testing |
| Enforce scenario-defined general violation criteria | `GRID-O03` resolved: workbook bus limits and validated equipment ratings are authoritative; hardcoded duplicates, the 60% OPF margin, and transformer unit mismatch remain implementation/data issues | Debugging reads limits from network/scenario data and validates units; Step 6/testing verifies multi-element reporting |
| Remove preliminary hosting-capacity path | `GRID-O08`; responsible researcher excluded hosting-capacity screening from the minimum baseline because the current code is scientifically and structurally insufficient | Later decluttering removes the current path while preserving general voltage/thermal reporting |
| Verify missing-data and failed-solve semantics | `preprocess_profiles()` can produce NaN after mapping and failed solves leave zero buffer rows | Targeted negative/missing-input and non-convergence diagnostics in later verification |

These recommendations are diagnostic only. No source modification or
intervention is authorized by Step 5 completion.

### 10.2 Executed input-data diagnostic

The following diagnostic was run from the repository root with the approved
`.venv` on Git revision `40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9`:

```powershell
@'
from pathlib import Path
import pandas as pd
import yaml
import pandapower as pp
from openpyxl import load_workbook

root = Path('.')
config = yaml.safe_load((root / 'config.yml').read_text())
profile_path = root / config['filename_pod_energy_exchange']
network_path = root / config['filename_data']
profile = pd.read_csv(profile_path, parse_dates=['datetime'])
profile['datetime'] = pd.to_datetime(profile['datetime'])
profile_index = profile['datetime'].sort_values()
profile_values = profile.drop(columns=['datetime'])
intervals = profile_index.diff().dropna().dt.total_seconds().div(60)
network_wb = load_workbook(network_path, read_only=True, data_only=True)
load_sheet = pd.read_excel(network_path, sheet_name='load')
bus_sheet = pd.read_excel(network_path, sheet_name='bus')
line_sheet = pd.read_excel(network_path, sheet_name='branch(line)')
trafo_sheet = pd.read_excel(network_path, sheet_name='branch(trafo)')

print('git_revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9')
print('pandapower_version=', pp.__version__)
print('config_delta_t=', config['delta_t'])
print('profile_rows_columns=', profile.shape)
print('profile_window=', profile_index.iloc[0], profile_index.iloc[-1])
print('profile_interval_minutes=', intervals.value_counts().to_dict())
print('profile_duplicate_timestamps=', int(profile['datetime'].duplicated().sum()))
print('profile_missing_values=', int(profile_values.isna().sum().sum()))
print('profile_zero_values=', int((profile_values == 0).sum().sum()))
print('profile_negative_values=', int((profile_values < 0).sum().sum()))
print('profile_columns=', len(profile_values.columns))
print('network_sheets=', network_wb.sheetnames)
print('network_rows=', {'bus': len(bus_sheet), 'load': len(load_sheet), 'line': len(line_sheet), 'trafo': len(trafo_sheet)})
print('load_rows_with_pod=', int(load_sheet['id_pod'].notna().sum()))
print('load_duplicate_pods=', int(load_sheet.loc[load_sheet['id_pod'].notna(), 'id_pod'].duplicated().sum()))
print('profile_load_pod_overlap=', len(set(load_sheet['id_pod'].dropna()) & set(profile_values.columns)))
print('load_pods_not_in_profile=', sorted(set(load_sheet['id_pod'].dropna()) - set(profile_values.columns)))
print('profile_pods_not_in_load=', sorted(set(profile_values.columns) - set(load_sheet['id_pod'].dropna())))
print('network_parameter_missing=', int(pd.concat([bus_sheet, load_sheet, line_sheet, trafo_sheet], ignore_index=True).isna().sum().sum()))
'@ | .venv\Scripts\python.exe -
```

Observed output:

```text
git_revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9
pandapower_version= 3.3.2
config_delta_t= 15Min
profile_rows_columns= (35040, 60)
profile_window= 2026-01-01 00:00:00 2026-12-31 23:45:00
profile_interval_minutes= {15.0: 35039}
profile_duplicate_timestamps= 0
profile_missing_values= 0
profile_zero_values= 0
profile_negative_values= 81370
profile_columns= 59
network_sheets= ['categories', 'load', 'bus', 'ext_grid', 'branch(line)', 'branch(trafo)', 'switch']
network_rows= {'bus': 56, 'load': 59, 'line': 54, 'trafo': 1}
load_rows_with_pod= 59
load_duplicate_pods= 0
profile_load_pod_overlap= 59
load_pods_not_in_profile= []
profile_pods_not_in_load= []
network_parameter_missing= 9410
```

The final aggregate missing-cell count is not used as a model-quality
conclusion because the workbook contains many optional or descriptive columns.
Relevant electrical and mapping fields were separately inspected: required
names, POD identifiers, power factors, bus voltage bounds, line endpoints, and
transformer parameters had zero missing values. The diagnostic did not run the annual power flow and does not establish sign
semantics or the engineering validity of a future user-supplied network.

### 10.3 Network workbook structure and user-input guidelines

The example workbook is retained as a baseline fixture proving that the GRID
module can construct and solve a network. It is not intended to establish
historical provenance or representativeness of a real distribution network.
For scientific use, the user must provide the network corresponding to the
same CACER Excel scenario and remains responsible for the engineering validity
of its topology, ratings, and impedances.

#### Structural assessment

The targeted workbook inspection found:

* all six active sheets and every code-consumed column are present;
* element names and load POD identifiers are unique;
* all bus references from the external grid, transformer, lines, switches, and
  loads resolve to declared buses;
* all 56 buses and all loads are connected to the external-grid component;
* voltage bounds, nominal voltages, line ratings, impedances, and power factors
  pass basic domain checks;
* the two zero-impedance workbook branches correspond to the two closed
  bus-bus switches expected by `create_lines()`; and
* all 59 load PODs match the inspected ENERGY profile columns.

This supports the schema as a viable starting point for a user-supplied network
interface. It does not prove that arbitrary workbooks using the same column
names are electrically valid or compatible with the current implementation.

Exact diagnostic executed from the repository root:

```powershell
@'
from collections import defaultdict, deque
from pathlib import Path
import pandas as pd, yaml
cfg = yaml.safe_load(Path('config.yml').read_text())
path = Path(cfg['filename_data'])
required = {
 'bus':['name','base kv','vmax','vmin','x','y'], 'ext_grid':['name','bus'],
 'branch(trafo)':['name','name from','name to','short circuit [%]','short circuit power factor','Snom [MVA]','pfe_kw','i0_percent'],
 'branch(line)':['name','name from','name to','r [ohm]','x [ohm]','rate [kA]'],
 'switch':['name','bus name','element','et','stato'],
 'load':['name','bus name','p_mw','power factor','id_pod']}
f = {s: pd.read_excel(path, sheet_name=s) for s in required}
buses=set(f['bus']['name']); refs=[]
for s,a,b in [('ext_grid','bus',None),('branch(trafo)','name from','name to'),('branch(line)','name from','name to'),('switch','bus name','element'),('load','bus name',None)]:
 for c in [a,b] if b else [a]: refs += list(set(f[s][c])-buses)
adj=defaultdict(set)
for s,a,b in [('branch(trafo)','name from','name to'),('branch(line)','name from','name to')]:
 for _,r in f[s].iterrows():
  if s!='branch(line)' or r['r [ohm]']!=0 or r['x [ohm]']!=0: adj[r[a]].add(r[b]); adj[r[b]].add(r[a])
for _,r in f['switch'].query("et == 'b' and stato == True").iterrows(): adj[r['bus name']].add(r['element']); adj[r['element']].add(r['bus name'])
seen={f['ext_grid']['bus'].iloc[0]}; q=deque(seen)
while q:
 n=q.popleft()
 for x in adj[n]:
  if x not in seen: seen.add(x); q.append(x)
profile=pd.read_csv(cfg['filename_pod_energy_exchange'],nrows=1).drop(columns=['datetime'])
print('revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9')
print('missing_sheets_or_columns=',{s:sorted(set(c)-set(f[s])) for s,c in required.items()})
print('duplicate_names=',{s:int(d.name.duplicated().sum()) for s,d in f.items()})
print('field_nulls=',{s:d[c].isna().sum().to_dict() for s,(d,c) in ((s,(f[s],required[s])) for s in required)})
print('unresolved_bus_references=',sorted(refs))
print('duplicate_pods=',int(f['load'].id_pod.duplicated().sum()))
print('pod_set_matches_profile=',set(f['load'].id_pod)==set(profile.columns))
print('invalid_bus_bounds=',int(((f['bus'].vmin<=0)|(f['bus'].vmin>=f['bus'].vmax)|(f['bus']['base kv']<=0)).sum()))
print('invalid_line_values=',int(((f['branch(line)']['r [ohm]']<0)|(f['branch(line)']['x [ohm]']<0)|(f['branch(line)']['rate [kA]']<=0)).sum()))
print('zero_impedance_lines=',int(((f['branch(line)']['r [ohm]']==0)&(f['branch(line)']['x [ohm]']==0)).sum()))
print('switch_types=',f['switch'].et.value_counts().to_dict())
print('reachable_buses=',len(seen),'of',len(buses),'unreachable=',sorted(buses-seen))
'@ | .venv\Scripts\python.exe -
```

Observed:

```text
revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9
missing_sheets_or_columns= {'bus': [], 'ext_grid': [], 'branch(trafo)': [], 'branch(line)': [], 'switch': [], 'load': []}
duplicate_names= {'bus': 0, 'ext_grid': 0, 'branch(trafo)': 0, 'branch(line)': 0, 'switch': 0, 'load': 0}
field_nulls= {'bus': {'name': 0, 'base kv': 0, 'vmax': 0, 'vmin': 0, 'x': 56, 'y': 56}, 'ext_grid': {'name': 0, 'bus': 0}, 'branch(trafo)': {'name': 0, 'name from': 0, 'name to': 0, 'short circuit [%]': 0, 'short circuit power factor': 0, 'Snom [MVA]': 0, 'pfe_kw': 0, 'i0_percent': 0}, 'branch(line)': {'name': 0, 'name from': 0, 'name to': 0, 'r [ohm]': 0, 'x [ohm]': 0, 'rate [kA]': 0}, 'switch': {'name': 0, 'bus name': 0, 'element': 0, 'et': 0, 'stato': 0}, 'load': {'name': 0, 'bus name': 0, 'p_mw': 59, 'power factor': 0, 'id_pod': 0}}
unresolved_bus_references= []
duplicate_pods= 0
pod_set_matches_profile= True
invalid_bus_bounds= 0
invalid_line_values= 0
zero_impedance_lines= 2
switch_types= {'b': 2}
reachable_buses= 56 of 56 unreachable= []
```

#### Required user-data contract

| Sheet | Required content and constraints |
|---|---|
| `bus` | Unique `name`; positive `base kv`; finite `vmin` and `vmax` with `0 < vmin < vmax`. Coordinates `x`/`y` may both be blank or both be finite; they affect plotting, not the power-flow equations. |
| `ext_grid` | At least one uniquely named external-grid row; `bus` must reference an existing bus. Every simulated network component containing a load must be reachable from an external-grid bus. |
| `branch(trafo)` | Unique `name`; valid `name from`/`name to` bus references; positive `Snom [MVA]`; finite short-circuit, power-factor, iron-loss, and no-load-current parameters compatible with pandapower. Current input does not expose tap positions or control. |
| `branch(line)` | Unique `name`; valid endpoint buses; non-negative `r [ohm]`/`x [ohm]`; positive `rate [kA]`. Because code fixes `length_km=1`, the workbook values currently act as total branch resistance/reactance in ohms. Capacitance is fixed to zero. A zero-impedance row is valid only when the same bus pair is represented by a bus-bus switch. |
| `switch` | Unique `name`; valid `bus name` and `element` bus references; Boolean `stato`. Although the sheet contains `et`, current construction forces `et='b'`; only bus-bus switches are supported by this interface. |
| `load` | Unique `name`; valid `bus name`; unique non-null `id_pod` matching exactly one active CACER POD; power factor in `(0,1]` or the accepted unity marker. The time-series exchange profile supplies operational active power. `p_mw` is nevertheless read during construction, so the future contract must either require a finite placeholder (zero is appropriate for a time-series-only load) or explicitly normalize missing values before network creation. |

Additional constraints:

* The canonical CACER POD set and network `load.id_pod` set must be equal
  unless an explicitly approved subset mode is introduced.
* Missing, extra, duplicated, or unmapped PODs must stop execution before
  profile conversion or `runpp()`.
* The workbook must describe network assets only. PV, BESS, HVAC, and user
  energy behavior remain represented in upstream CACER/ENERGY outputs and
  must not be duplicated as network generators or storage unless a separate
  supported mode is approved.
* Numeric cells required by the active constructor must be finite; formulas,
  units, and allowed ranges should be documented in a user-facing template.
* The simulator should validate sheet names, required columns, uniqueness,
  references, numeric domains, connectivity, supported switch types, and POD
  identity before constructing or solving the network.

#### Schema limitations for later debugging/testing

The current baseline has all `bus.x`/`bus.y` cells blank, which is compatible
with the constructor's optional-geodata branch. It also has all `load.p_mw`
cells blank; this works in the demonstrated time-series path because every
timestep overwrites `network.load["p_mw"]`, but it is an ambiguous input
contract and should not be silently relied upon.

Later testing should include:

1. a valid minimal workbook and the retained baseline workbook;
2. missing sheet/column and non-numeric required-field cases;
3. duplicate names/PODs and unresolved bus references;
4. disconnected load islands and missing external-grid coverage;
5. invalid voltage, impedance, rating, transformer, and power-factor values;
6. unsupported line/transformer switch types;
7. zero-impedance branches with and without a matching bus switch; and
8. exact CACER/POD match plus missing, extra, and reordered POD cases.

`GRID-O02` is resolved for Step 5: historical provenance of the baseline
fixture is not required, and the schema's suitability, constraints, and
limitations have been assessed. Formalizing the user-facing contract,
implementing fail-fast validation, and executing negative tests are explicitly
deferred to debugging and testing before arbitrary user-provided networks are
accepted.

#### General voltage/thermal criteria coherence

On 2026-12-23, the responsible GRID researcher approved
**scenario-defined technical limits** for the minimum baseline:

* per-bus voltage bounds and per-asset electrical ratings belong to the
  user-supplied network workbook;
* reporting policy and any global warning/planning margin belong in
  `config.yml`;
* general GRID reporting must read those scenario values rather than duplicate
  physical thresholds in code; and
* the minimum baseline reports technical limit exceedances and does not claim
  regulatory compliance.

The current values are only partly coherent:

* hardcoded 0.95/1.05 p.u. reporting matches this fixture's `bus.vmin/vmax`,
  but is a duplicate source that can diverge for another user network;
* line and transformer `>100%` reporting is coherent with pandapower loading
  relative to the modeled `max_i_ka` and `sn_mva`;
* the hardcoded line `max_loading_percent=60` is a separate OPF/planning margin,
  not the same criterion as a 100% continuous-rating exceedance, and must not
  be presented as the general violation threshold unless configured as such;
* the removed hosting-capacity path's ±10%, 5%, and duration rules are not part
  of the minimum-baseline policy; and
* the workbook stores `Snom [MVA]=630`, which the constructor passes to
  pandapower as 630 MVA. The researcher confirmed that the intended asset is
  **630 kVA = 0.63 MVA**. This is a confirmed input-unit discrepancy that makes
  current transformer loading percentages scientifically unusable until later
  correction and regression testing.

Exact diagnostic executed from the repository root:

```powershell
@'
import pandas as pd, pandapower as pp, yaml
cfg=yaml.safe_load(open('config.yml'))
p=cfg['filename_data']
b=pd.read_excel(p,sheet_name='bus')
l=pd.read_excel(p,sheet_name='branch(line)')
t=pd.read_excel(p,sheet_name='branch(trafo)')
net=pp.from_pickle(cfg['folder_network']+'example.p')
print('revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9')
print('bus_voltage_bounds=',sorted(set(zip(b.vmin,b.vmax))))
print('line_rating_kA=',sorted(l['rate [kA]'].unique().tolist()))
print('workbook_transformer_Snom_MVA=',t['Snom [MVA]'].tolist())
print('modeled_transformer_sn_mva=',net.trafo.sn_mva.tolist())
print('researcher_confirmed_transformer_rating=630 kVA = 0.63 MVA')
'@ | .venv\Scripts\python.exe -
```

Observed:

```text
revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9
bus_voltage_bounds= [(0.95, 1.05)]
line_rating_kA= [0.6]
workbook_transformer_Snom_MVA= [630]
modeled_transformer_sn_mva= [630.0]
researcher_confirmed_transformer_rating=630 kVA = 0.63 MVA
```

### 10.4 Pandapower 3.3.2 theoretical correspondence

For this audit, the authoritative dependency contract is:

1. the installed pandapower 3.3.2 API and docstrings;
2. the official version-matched pandapower documentation:
   [balanced AC power flow](https://pandapower.readthedocs.io/en/v3.3.2/powerflow/ac.html),
   [units and conventions](https://pandapower.readthedocs.io/en/v3.3.2/about/units.html),
   [load](https://pandapower.readthedocs.io/en/v3.3.2/elements/load.html),
   [static generator](https://pandapower.readthedocs.io/en/v3.3.2/elements/sgen.html),
   [line](https://pandapower.readthedocs.io/en/v3.3.2/elements/line.html), and
   [transformer](https://pandapower.readthedocs.io/en/v3.3.2/elements/trafo.html);
3. pandapower's documented delegation of the balanced AC solve to PYPOWER.

These are treated as **verified theoretical correspondence** for the external
dependency, not as historical provenance for CACER. The audit verifies that
CACER supplies and interprets this documented model correctly; it does not
independently re-prove the Newton-Raphson algorithm.

#### Correspondence assessment

| Topic | Pandapower 3.3.2 contract | CACER use | Assessment |
|---|---|---|---|
| Solver | Balanced AC power flow; `algorithm="nr"` uses the PYPOWER Newton-Raphson implementation | `run_single_power_flow()` calls `runpp(algorithm="nr")` | PASS |
| Initialization | Flat initialization is supported; prior `res_bus` values can initialize iterative time-series solves | First successful solve uses `"flat"`; later solves use `"results"` | PASS |
| Convergence | `tolerance_mva` is the nodal P/Q mismatch termination criterion in MVA; iteration count is configurable | `1e-6 MVA`, maximum 20 iterations | Supported explicit numerical choice; runtime convergence observed for the baseline |
| Electrical units | Balanced three-phase power uses MW/Mvar/MVA; bus voltage is p.u. relative to `vn_kv`; line impedance is Ω/km; current rating is kA | CACER converts timestep kWh to MW, supplies Mvar, kV, p.u., Ω with fixed 1 km, and kA | PASS subject to the documented user-input contract and corrected transformer unit |
| Load model | Load is a PQ element in consumer convention; positive P/Q means consumption/absorption | Positive exchange is assigned as load; scalar power factor derives Q | PASS |
| Net injection | Official documentation recommends positive `sgen` for generation rather than negative load | CACER represents signed net POD exchange as negative load for injection | Accepted CACER convention: equivalent for the current balanced constant-PQ model, documented and regression-tested below |
| Transformer | Default T-model; loading defaults to current-based maximum of both sides; `sn_mva` is MVA | CACER relies on these defaults | Model correspondence PASS; baseline `630` versus confirmed `0.63 MVA` remains a separate corrected-input requirement under `GRID-O03` |
| Lines | `length_km`, Ω/km, nF/km, and `max_i_ka` define the line model | CACER fixes 1 km and zero capacitance, so workbook Ω values act as total branch impedance | Supported simplification with applicability limits documented in the user-input contract |
| Scope | Balanced steady-state AC power flow | CACER uses balanced annual sequential snapshots | Appropriate for steady-state voltage/loading/loss assessment; not evidence for unbalance, dynamics, protection, harmonics, or temperature-dependent behavior |

The official documentation recommends using `sgen` for generation. The
responsible GRID researcher approved CACER's signed net-load convention on
2026-12-23 because the ENERGY-GRID boundary supplies one net exchange per POD,
and splitting it into a second generation representation risks duplicating
upstream generation semantics. This convention is limited to balanced
constant-PQ net exchange and must remain covered by regression testing.

#### Installed API evidence

Command:

```powershell
@'
import inspect, pandapower as pp
sig=inspect.signature(pp.runpp)
print('pandapower_version=',pp.__version__)
for name in ['algorithm','calculate_voltage_angles','init','max_iteration','tolerance_mva','trafo_model','trafo_loading','check_connectivity','voltage_depend_loads','tdpf']:
 print(name,'=',sig.parameters[name].default)
'@ | .venv\Scripts\python.exe -
```

Observed:

```text
pandapower_version= 3.3.2
algorithm = nr
calculate_voltage_angles = True
init = auto
max_iteration = auto
tolerance_mva = 1e-08
trafo_model = t
trafo_loading = current
check_connectivity = True
voltage_depend_loads = True
tdpf = False
```

#### Signed-load equivalence diagnostic

The following isolated check compared the current signed-load representation
with an equivalent model in which negative loads were replaced by positive
`sgen` injections at the same buses:

```powershell
@'
import copy, math
import numpy as np, pandas as pd, pandapower as pp, yaml
cfg=yaml.safe_load(open('config.yml'))
base=pp.from_pickle(cfg['folder_network']+'example.p')
profile=pd.read_csv(cfg['filename_pod_energy_exchange'],parse_dates=['datetime']).set_index('datetime')
loads=pd.read_excel(cfg['filename_data'],sheet_name='load').set_index('name').loc[base.load['name']]
row=profile.loc[(profile.lt(0).any(axis=1)) & (profile.gt(0).any(axis=1))].iloc[0]
e=row[loads['id_pod']].to_numpy(float); p=e/0.25/1000
pf=loads['power factor'].astype(float).to_numpy(); q=p*np.tan(np.arccos(pf))
kwargs=dict(algorithm='nr',init='flat',tolerance_mva=1e-6,max_iteration=20,numba=False,verbose=False)
a=copy.deepcopy(base); a.load['p_mw']=p; a.load['q_mvar']=q; pp.runpp(a,**kwargs)
b=copy.deepcopy(base); neg=p<0; b.load['p_mw']=np.where(neg,0,p); b.load['q_mvar']=np.where(neg,0,q)
for i in np.where(neg)[0]: pp.create_sgen(b,b.load.iloc[i].bus,p_mw=-p[i],q_mvar=-q[i],name='equiv_'+str(i))
pp.runpp(b,**kwargs)
print('revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9')
print('timestamp=',row.name,'negative_loads=',int(neg.sum()),'positive_loads=',int((p>0).sum()))
print('both_converged=',a.converged,b.converged)
print('max_bus_vm_difference=',float(np.max(np.abs(a.res_bus.vm_pu-b.res_bus.vm_pu))))
print('max_bus_angle_difference_deg=',float(np.max(np.abs(a.res_bus.va_degree-b.res_bus.va_degree))))
print('max_line_loading_difference_percent=',float(np.max(np.abs(a.res_line.loading_percent-b.res_line.loading_percent))))
print('max_trafo_loading_difference_percent=',float(np.max(np.abs(a.res_trafo.loading_percent-b.res_trafo.loading_percent))))
print('ext_grid_p_difference_mw=',float(abs(a.res_ext_grid.p_mw.iloc[0]-b.res_ext_grid.p_mw.iloc[0])))
print('ext_grid_q_difference_mvar=',float(abs(a.res_ext_grid.q_mvar.iloc[0]-b.res_ext_grid.q_mvar.iloc[0])))
'@ | .venv\Scripts\python.exe -
```

Observed:

```text
revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9
timestamp= 2026-01-01 07:30:00 negative_loads= 5 positive_loads= 54
both_converged= True True
max_bus_vm_difference= 0.0
max_bus_angle_difference_deg= 0.0
max_line_loading_difference_percent= 0.0
max_trafo_loading_difference_percent= 0.0
ext_grid_p_difference_mw= 0.0
ext_grid_q_difference_mvar= 0.0
```

`GRID-O01` is resolved for Step 5. Later testing should retain at least one
mixed withdrawal/injection equivalence fixture and revisit the convention if
CACER introduces voltage-dependent loads, asymmetric power flow, separate
network generators, or another model where the equivalence no longer holds.

### 10.5 Pandapower capability and aggregation-policy assessment

#### Capability result

The installed dependency is `pandapower 3.3.2`, matching
`requirements.txt`. Without modifying simulator source, the existing
`load_time_series(..., resample_interval="15Min")`,
`preprocess_profiles()`, `run_single_power_flow()`, and
`run_time_series_pf()` paths were exercised on the saved example network and
the existing 15-minute exchange profile. One isolated 15-minute solve and a
four-timestep sequential 15-minute run both converged and produced populated
result tables. This is evidence that pandapower imposes no observed
15-minute execution limitation for this network and input range.

The diagnostic is not an annual 35,040-timestep performance or scientific
validation run. It does not establish that all possible 15-minute scenarios
converge, nor does it validate exchange sign, scenario identity, missing-data
handling, or violation criteria.

#### Approved-policy result

The audit artifacts establish two distinct policy statements:

1. The approved historical composite reference baseline explicitly executed
   GRID for 8,760 hourly timesteps and recorded “hourly grid aggregation” as
   its baseline treatment (`audit/reference-baseline.md` and
   `audit/repository-functional-map.md`).
2. `GRID-REQ-06` states that `config.yml:delta_t` **must control GRID
   execution** unless a verified pandapower limitation requires another
   interval. The capability diagnostic found **no such limitation**:
   pandapower 3.3.2 and the existing GRID path successfully executed
   15-minute inputs.

Accordingly, the audit records the requirement as the required debugging
target: GRID must verify and implement propagation of the configured
`delta_t`, with the current `15Min` configuration producing 15-minute grid
execution. Hourly aggregation remains an observed property of the historical
reference baseline, not an accepted justification for the current behavior.
Any deviation from `config.yml:delta_t` would require a separately documented
technical limitation and human-approved requirement change; none currently
exists.

#### Exact capability diagnostic

Command executed from the repository root with `.venv`:

```powershell
@'
from pathlib import Path
import yaml
from src.Functions_Grid_Simulator_1 import load_network
from src.Functions_Grid_Simulator_2 import load_configuration, load_time_series, preprocess_profiles, initialize_result_buffers, run_single_power_flow, run_time_series_pf

config = load_configuration()
network = load_network('example')
data_15 = load_time_series(config, resample_interval='15Min')
df_p, df_q = preprocess_profiles(config, network, data_15)
first_timestamp = data_15.index[0]
run_single_power_flow(network, df_p[first_timestamp].values, df_q[first_timestamp].values, first_run=True)

short_index = data_15.index[:4]
short_network = load_network('example')
short_p = df_p.loc[:, short_index]
short_q = df_q.loc[:, short_index]
buffers = initialize_result_buffers(short_network, len(short_index))
run_time_series_pf(short_network, short_index, short_p, short_q, buffers)
voltage_rows = buffers['bus_vm']
nonzero_rows = int((voltage_rows.sum(axis=1) > 0).sum())

hourly = load_time_series(config, resample_interval='1H')
print('git_revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9')
print('pandapower_version=3.3.2')
print('configured_delta_t=', config['delta_t'])
print('15min_profile_shape=', data_15.shape)
print('15min_interval_minutes=', (data_15.index[1] - data_15.index[0]).total_seconds() / 60)
print('15min_preprocessed_shapes=', df_p.shape, df_q.shape)
print('single_15min_run_converged=', bool(network.converged))
print('single_15min_result_tables=', len(network.res_bus), len(network.res_line), len(network.res_trafo), len(network.res_load))
print('short_15min_timesteps=', len(short_index))
print('short_15min_nonzero_voltage_rows=', nonzero_rows)
print('short_15min_expected_voltage_rows=', len(short_index))
print('short_15min_all_converged=', nonzero_rows == len(short_index))
print('hourly_profile_shape=', hourly.shape)
print('hourly_interval_minutes=', (hourly.index[1] - hourly.index[0]).total_seconds() / 60)
print('annual_energy_difference_kwh=', float(hourly.to_numpy().sum() - data_15.to_numpy().sum()))
print('active_solver_default_resample_interval=1H')
'@ | .venv\Scripts\python.exe -
```

Observed result:

```text
git_revision=40dbfa2da00fb562fa6d9cba47797b71ef6c4fa9
pandapower_version=3.3.2
configured_delta_t= 15Min
15min_profile_shape= (35040, 59)
15min_interval_minutes= 15.0
15min_preprocessed_shapes= (59, 35040) (59, 35040)
single_15min_run_converged= True
single_15min_result_tables= 56 52 1 59
short_15min_timesteps= 4
short_15min_nonzero_voltage_rows= 4
short_15min_expected_voltage_rows= 4
short_15min_all_converged= True
hourly_profile_shape= (8760, 59)
hourly_interval_minutes= 60.0
annual_energy_difference_kwh= -2.9103830456733704e-11
active_solver_default_resample_interval=1H
```

#### Later debugging/testing handoff

Record this assessment as the Step 5 resolution of `GRID-O06` and as supporting
evidence for later implementation verification:

* **Confirmed:** no 15-minute pandapower capability blocker was observed.
* **Confirmed:** the current active solver defaults to hourly resampling.
* **Approved baseline fact:** the historical composite GRID baseline is hourly.
* **Resolved requirement:** `config.yml:delta_t` must control GRID execution;
  for the current baseline this means 15-minute execution.
* **Required later debugging/test:** propagate the configured interval through
  the active GRID path and execute the complete representative period.
  Compare timestamp coverage, energy conservation, convergence count,
  voltage/thermal extrema, and result schema against explicit acceptance
  criteria. Do not treat annual energy conservation alone as proof that
  hourly and 15-minute grid results are equivalent.

### 10.6 `GRID-O04`/`GRID-O05` boundary interpretation and test handoff

These two open items concern different properties of the ENERGY-to-GRID
boundary and must not be merged:

#### `GRID-O04` — exchange sign

The sign algebra is visible in the current implementation:

1. `simulate_timestep_single_user()` defines
   `interscambio_rete = Eprod - Eut - E_terminal_real`, with positive values
   documented as energy injected and negative values as energy taken from the
   grid (`src/Functions_Energy_Model.py:196-217`).
2. It stores withdrawal as `Eprel = -min(0, interscambio_rete)` and injection
   as `Eimm = max(0, interscambio_rete)`, so both are non-negative magnitudes.
3. `export_energy_exchange_profiles_csv()` writes
   `Eprel - Eimm` (`src/Functions_Energy_Model.py:1454-1480`). Therefore, the
   exported CSV convention is:
   - positive value: net withdrawal/consumption;
   - negative value: net injection/generation;
   - zero: no net exchange.
4. GRID assigns that value directly to `network.load["p_mw"]` after unit
   conversion (`src/Functions_Grid_Simulator_2.py:470-518`). This is
   algebraically compatible with pandapower's positive-load convention:
   positive CSV values become positive consumption and negative values become
   negative net injection represented through the load element.

`GRID-O04` is therefore resolved for Step 5: the implemented algebra is
code-traceable and dimensionally compatible with the GRID consumer. Runtime
confirmation that the active producer-consumer boundary preserves that value
is deferred to Step 6, the `INT-07` interface review, and later testing.

#### `GRID-O05` — scenario identity and POD mapping

Scenario identity asks whether the profile and network describe the same
configured users and run, independently of whether the sign is correct. The
current initializer temporarily modifies the CACER workbook, derives a
companion 59-POD registry, reruns LOAD/PV/ENERGY/exchange calculations, restores
the workbook, and then the solver consumes that generated CSV
(`src/Functions_Grid_Simulator_2.py:923-1005`). The approved requirement is
instead that GRID consume the active canonical CACER scenario and fail fast if
the GRID mapping and CACER scenario differ (`GRID-REQ-02`/`GRID-REQ-03`).

The required boundary invariant is therefore:

* every GRID load maps to one active CACER POD;
* no active CACER POD is silently omitted or replaced;
* there are no duplicate or extra POD mappings unless an explicitly approved
  subset contract exists;
* profile timestamps, simulation period, timestep, and scenario/configuration
  identity match the active ENERGY run; and
* a mismatch raises an actionable error before power flow, rather than
  producing a numerically converged but scientifically unrelated result.

#### Targeted boundary test specification

The later ENERGY-GRID test should use one traceable POD and timestamp plus the
full identity set. It should:

1. capture the ENERGY inputs and calculated `Eut`, `Eprod`, `E_terminal_real`,
   `Eprel`, `Eimm`, and exported CSV value;
2. independently recompute
   `Ecsv = Eprel - Eimm` and verify the exported value equals `Ecsv`;
3. verify the GRID mapped value equals `Ecsv` for the same POD/timestamp before
   conversion, and equals `Ecsv / (1000 * delta_t_hours)` in MW after conversion;
4. verify the external-grid response has the expected direction for a
   deliberately selected withdrawal and injection case, using the approved
   pandapower sign convention;
5. compare the ordered POD set, timestamp coverage, configured timestep, and
   scenario/configuration identity between ENERGY output and the GRID mapping;
6. repeat with a missing, extra, duplicate, or reordered POD and confirm that
   execution fails before `runpp()` with an actionable diagnostic.

Expected outcomes are a passing sign trace and a fail-fast identity check.
The test is not yet executed because the canonical scenario identity/manifest
contract and the jointly approved boundary fixture have not been established.
This is a later debugging/testing prerequisite, not evidence that the current
companion 59-POD path satisfies the requirement.

### 10.7 Step 5 checklist status and exit gate

| Check | Status | Evidence / limitation |
|---|---|---|
| Physical meaning, dimensional consistency, assumptions, simplifications, applicability, and numerical choices assessed | PASS | Model-quality assessment above; dimensional conversion is traceable, while applicability limits are explicit |
| Explicit strengths, weaknesses, applicability limits, and later improvement areas recorded | PASS | Section 10.1, linked to `GRID-O02`–`GRID-O08` and later verification/interface routes |
| Scientific/technical references and approved requirements compared | PASS | `GRID-REQ-01`–`GRID-REQ-07`, the approved historical baseline, the installed pandapower 3.3.2 API, and official version-matched documentation were compared. `GRID-O01`, `GRID-O03`, and `GRID-O06` are resolved with later regression/implementation work assigned. |
| Input provenance and suitability assessed | PASS | Baseline network/profile locations, structures, transformations, and suitability were assessed. `GRID-O02` is resolved for Step 5 because the workbook is an execution fixture and its schema contract is documented; validator implementation and negative tests are deferred. |
| Relevant transformations, units, time changes, missing-data handling, and information loss traced | PASS | Register and diagnostic document 15-minute source data, hourly sum aggregation, kWh-to-MW/Mvar conversion, and the absence of observed profile NaNs |
| Consequential uncertainties classified | PASS | `GRID-O01`–`GRID-O04`, `GRID-O06`, and `GRID-O08` are resolved for Step 5 with downstream work explicitly assigned. `GRID-O05` and `GRID-O07` retain classified impact and ownership for later phases. No unclassified Step 5 uncertainty remains. |

**Step 5 gate: COMPLETE — confirmed by responsible GRID researcher Giulia
Giacomini on 2026-12-23.**
Scientific suitability and input provenance have been assessed to the extent
available evidence allows, and every consequential uncertainty is classified
with its downstream owner and acceptance evidence. `GRID-O01` is resolved
through the official pandapower 3.3.2 dependency contract and the accepted,
regression-tested signed net-load convention. `GRID-O03` is resolved through
scenario-defined technical limits, with the confirmed 630 kVA/MVA discrepancy
and hardcoded duplicates deferred to debugging/testing. `GRID-O08` is resolved
by excluding hosting-capacity screening from the minimum baseline and making
the current incomplete path a later removal candidate while preserving general
voltage/thermal reporting. Historical workbook provenance, runtime
producer-consumer verification, scenario-identity implementation, configured
timestep propagation, and validator implementation do not block Step 5 because
their requirements and later verification are explicitly recorded.
`GRID-O05` remains a classified interface/integration discrepancy for later
Steps 6 and 9 plus debugging/testing. This gate confirms technical completion
of Step 5 only; it does not authorize code changes or automatically authorize
Step 6.

## 11. Step 4 checklist and exit gate

| Check | Status | Evidence / limitation |
|---|---|---|
| Scientific calculations and contributing functions identified | PASS | `GRID-M01`–`GRID-M04`; active functions mapped above |
| Implemented equations reconstructed with variables, units, and time conventions | PASS | Sections 2–5; source revision recorded in header |
| Numerical methods, initial/boundary conditions, and assumptions documented | PASS | Newton-Raphson API settings, initialization, convergence handling, fixed line/tap assumptions documented |
| Equation-to-function mapping completed | PASS | Section 6 |
| Intended requirements reviewed and separated from code observations | PASS | `GRID-REQ-01`–`GRID-REQ-07` in the functional map and Section 7 |
| Theoretical references classified | PASS | `GRID-O01` uses the installed pandapower 3.3.2 API and official version-matched documentation as verified theoretical correspondence for the dependency. `GRID-O03` uses the approved scenario-defined technical-reporting contract without a regulatory-compliance claim. |
| Significant ambiguities resolved or recorded | OPEN | Step 5 has resolved the general violation policy (`GRID-O03`), implemented exchange sign (`GRID-O04`), timestep capability/policy (`GRID-O06`), and hosting-capacity scope (`GRID-O08`). Scenario-validation implementation (`GRID-O05`) and general reporting implementation verification (`GRID-O07`) are deferred. |

### 11.1 Carried-forward item register and Step 5 dispositions

#### `GRID-O01` — AC power-flow theoretical correspondence

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED / VERIFIED THEORETICAL CORRESPONDENCE.** The installed pandapower 3.3.2 API and official version-matched documentation define the dependency contract; CACER's use is compared in Section 10.4. |
| Evidence currently available | Official AC power-flow, unit/sign, load, sgen, line, and transformer documentation; installed API defaults; annual convergence evidence; and the signed-load versus `sgen` equivalence diagnostic. |
| Accepted convention | CACER uses signed net POD exchange on a load element. Positive means withdrawal and negative means injection. Although pandapower recommends `sgen` for generation, the tested balanced constant-PQ formulations were numerically identical, and the researcher approved the net-load convention. |
| Applicability limit | Correspondence applies to balanced steady-state constant-PQ snapshots. It does not validate unbalanced, dynamic, protection, harmonic, or temperature-dependent studies. |
| Deferred work | Testing retains a mixed withdrawal/injection equivalence fixture and reassesses the convention if the element model or study type changes. |
| Blocking scope | Does not block Step 5. |

#### `GRID-O02` — Network input schema and validation contract

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED / DEFERRED IMPLEMENTATION.** Historical provenance is not required because the workbook is a baseline execution fixture. Section 10.3 assesses the schema and records the user-data contract. |
| Deferred work | Debugging formalizes and enforces the contract with fail-fast validation; testing covers malformed, electrically invalid, disconnected, unsupported, and CACER-mismatched inputs. |
| Evidence currently available | The baseline contains all active sheets/columns; unique element/POD identifiers; valid bus references and basic numeric domains; 56 buses connected to the external grid; two zero-impedance branches represented by bus switches; and exact overlap between 59 load PODs and the inspected ENERGY profile. Section 10.3 records the executed structural assessment and field semantics. |
| Potential impact | A workbook can share the baseline's sheet names yet still map the wrong CACER users, contain invalid electrical values, create disconnected islands, or rely on unsupported element semantics. It may then fail obscurely or produce a converged but scientifically unrelated result. |
| Blocking scope | Does not block Step 5 or use of the retained baseline fixture. It blocks later acceptance of arbitrary user-provided networks. |
| Owner / closure condition | GRID researcher/coordinator: approve the Section 10.3 user-data contract; debugging adds fail-fast validation; testing covers the valid template plus malformed schema, domain, topology, and POD-identity cases. The user/data owner remains responsible for engineering validity of supplied parameters. |

#### `GRID-O03` — General voltage and thermal criteria

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED POLICY / DEFERRED IMPLEMENTATION.** On 2026-12-23, the responsible GRID researcher approved scenario-defined technical limits for minimum-baseline reporting without a regulatory-compliance claim. |
| Approved source of truth | Per-bus voltage bounds and per-asset electrical ratings belong to the user network workbook; reporting policy/global warning margins belong in `config.yml`; reporting must not duplicate scenario limits in code. |
| Evidence currently available | The baseline workbook uses 0.95/1.05 p.u. and 0.6 kA line ratings. General reporting hardcodes matching voltage bounds and checks loading above 100%. Line construction separately hardcodes a 60% OPF margin. The workbook/model currently uses 630 MVA for a researcher-confirmed 630 kVA transformer. |
| Confirmed discrepancy | `Snom [MVA]=630` is passed as `sn_mva=630`, but the intended rating is 0.63 MVA. Current transformer loading percentages are not scientifically valid. |
| Deferred work | Debugging corrects the transformer unit, makes general reporting read scenario limits/ratings, and moves any global warning/planning margin to configuration. Testing verifies alternate scenario limits, 100% asset-rating boundaries, and corrected transformer loading. |
| Blocking scope | Does not block Step 5. It blocks acceptance of current transformer thermal results and generic user-scenario reporting until corrected and tested. |

#### `GRID-O04` — ENERGY exchange meaning and sign convention

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED / DEFERRED RUNTIME VERIFICATION.** ENERGY exports `Eprel - Eimm`: positive values are net withdrawal and negative values are net injection. GRID maps the converted value directly to pandapower's consumer-convention load. |
| Evidence currently available | Section 10.6 traces `simulate_timestep_single_user()` and `export_energy_exchange_profiles_csv()` through `preprocess_profiles()` and records the exact algebra and physical interpretation. |
| Deferred work | Step 6 and `INT-07` trace one withdrawal and one injection through the active producer-consumer boundary; later testing preserves the contract. |
| Potential impact | A reversed sign would exchange consumption and generation, altering voltage, line loading, losses, and external-grid direction while still permitting numerical convergence. |
| Blocking scope | Does not block Step 5. Runtime sign-sensitive acceptance remains blocked until the deferred trace passes. |
| Owner / closure condition | ENERGY and GRID owners execute/review the Step 6 boundary trace; testing retains withdrawal and injection fixtures. |

#### `GRID-O05` — Scenario identity and POD mapping evidence

| Field | Detail |
|---|---|
| Why this is not `PASS` | The intended behavior is **not ambiguous**: `GRID-REQ-02` and `GRID-REQ-03` require the active CACER scenario/users and fail-fast behavior on mismatch. What remains open is the executable identity contract and evidence needed to prove compliance. The current companion 59-POD workflow is already known to be non-compliant with that requirement. |
| Evidence currently available | The initializer temporarily creates a 59-POD scenario from the grid workbook, reruns upstream models, and restores the two-user workbook. `preprocess_profiles()` performs an inner POD join and only prints missing-POD warnings. |
| Missing evidence | A canonical scenario/run identifier; required comparison fields; validation of missing, extra, duplicate, and reordered PODs; confirmation that the grid mapping covers exactly the configured CACER users while allowing non-user topology buses. |
| Potential impact | Profiles may be silently assigned to a different scenario or incomplete user set, producing internally consistent but scientifically unrelated grid results. |
| Blocking scope | Blocks integration compliance and later debugging acceptance criteria. It does not block reconstruction of the current companion workflow. |
| Owner / closure condition | Coordinator with ENERGY and GRID owners: define the identity manifest/mapping invariant and a fail-fast validation contract consistent with `GRID-REQ-02` and `GRID-REQ-03`. |

#### `GRID-O06` — Timestep control and aggregation policy

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED REQUIREMENT / DEFERRED IMPLEMENTATION.** The installed pandapower 3.3.2 and existing GRID path execute 15-minute inputs; no dependency limitation was found. `GRID-REQ-06` therefore requires `config.yml:delta_t` to control GRID. |
| Evidence currently available | Section 10.5 preserves the exact one-step and four-step 15-minute diagnostics, all converged with populated result tables. The active solver's `"1H"` default remains a confirmed implementation discrepancy. |
| Deferred work | Debugging propagates `config.yml:delta_t`; testing executes the complete representative period and checks timestamp coverage, convergence, energy preservation, voltage/thermal extrema, and result schema. |
| Potential impact | Hourly summation and averaging-equivalent conversion remove intra-hour extrema. This can suppress voltage or thermal peaks that a 15-minute simulation would expose. |
| Blocking scope | Does not block Step 5. It blocks debugging/testing acceptance of the current implementation against `GRID-REQ-06`. |
| Owner / closure condition | GRID debugging owner implements propagation; testing owner verifies both supported configured intervals and malformed/incomplete timestamp handling. |

#### `GRID-O07` — Applicability of implemented violation helpers

| Field | Detail |
|---|---|
| Step 5 disposition | **CLASSIFIED / DEFERRED VERIFICATION.** General bus-voltage, line-loading, and transformer-loading reporting remains in scope under the scenario-defined `GRID-O03` policy. The separate hosting-capacity helpers are excluded under `GRID-O08`. |
| Evidence currently available | `bus_voltage_violations_analysis()` evaluates all columns but hardcodes 0.95/1.05; line and transformer helpers evaluate all columns above 100% of modeled rating. Scenario-specific limits are not passed into these functions. |
| Expected behavior | General reporting reads each bus/asset's validated scenario limit and reports every violating element and relevant extrema. It makes no regulatory-compliance claim. |
| Deferred work | Step 6 verifies multi-element and no-violation cases; debugging removes hardcoded duplicates and uses validated network/configuration values; testing covers alternate limits and corrected transformer units. |
| Blocking scope | Does not block Step 5. It blocks acceptance of the current helpers as generic user-scenario reporting. |
| Owner / closure condition | GRID verification/debugging/testing owners implement and verify the scenario-defined reporting contract while preserving result schemas needed downstream. |

#### `GRID-O08` — Hosting-capacity path and result-shape compatibility

| Field | Detail |
|---|---|
| Step 5 disposition | **RESOLVED / LATER REMOVE.** On 2026-12-23, the responsible GRID researcher excluded hosting-capacity screening from the minimum CACER baseline and classified the current preliminary implementation as a later removal candidate. General voltage and thermal violation reporting remains preserved. |
| Evidence currently available | Static comparison of the helper's indexing with `build_result_dataframes()` output; the annual baseline confirms only the flat result shape. |
| Rationale | The wrapper expects a nested month/day-type result structure not produced by the active annual solver; no active caller/adapter exists; its helpers return during the first element; and its scientific criteria are not approved. Completing a proper hosting-capacity study would require a separately specified scientific feature, not preservation of this incomplete path. |
| Blocking scope | Does not block Step 5 or the annual power-flow model. Removal remains unauthorized until the decluttering phase. |
| Owner / closure condition | Decluttering owner removes `preliminar_check_hc_analysis_TS()`, `SSVV_check()`, `RVC_check()`, `thermal_limits_check()`, and `check_overloading()` after dependency checks, while preserving and later verifying the separate general voltage/thermal reporting helpers. |

### 11.2 Deferred-work register

This table records work that is deliberately outside Step 5. Deferral does not
mean acceptance of the current implementation.

| Item | Step 5 disposition | Assigned later phase | Required evidence / acceptance condition |
|---|---|---|---|
| `GRID-O01` signed net-load convention | Pandapower correspondence and balanced-PQ equivalence resolved | Testing | Preserve a mixed withdrawal/injection equivalence fixture; reassess if element models or study type change |
| `GRID-O02` user network schema enforcement | Scientific/schema assessment complete | Debugging; Testing | Fail-fast workbook validator; valid baseline/minimal fixtures; malformed schema, domain, topology, switch-type, and POD-identity cases |
| `GRID-O04` active-boundary sign verification | Implemented algebra resolved | Step 6; Step 9 `INT-07`; Testing | Trace withdrawal and injection from ENERGY quantities through exported CSV, GRID MW conversion, and external-grid direction |
| `GRID-O05` canonical scenario identity | Requirement discrepancy classified | Step 6; Step 9 `INT-12`; Debugging; Testing | Approved identity invariant/manifest; GRID consumes existing active-scenario outputs; missing/extra/duplicate/mismatched PODs fail before `runpp()` |
| `GRID-O06` configured timestep propagation | Capability and policy resolved | Debugging; Testing | `config.yml:delta_t` controls execution; complete 15-minute reference run plus supported-hourly regression; timestamp, convergence, extrema, energy, and schema checks |
| `GRID-O03`/`GRID-O07` general limit reporting | Scenario-defined policy resolved; implementation limitations and 630 kVA/MVA discrepancy classified | Step 6; Debugging; Testing | Correct transformer rating to 0.63 MVA; read bus/asset limits from the scenario; configure any global margin; cover every element and alternate scenario limits |
| `GRID-O08` preliminary hosting-capacity path | Excluded from minimum baseline; current code is a later removal candidate | Decluttering | Confirm no external/dynamic caller; remove only the hosting-capacity wrapper/check group; preserve general voltage/thermal reporting and rerun import/baseline preservation checks |
| Missing/NaN profile and POD handling | Data-handling risk identified in the functional map | Step 6; Debugging; Testing | Missing values/timestamps/PODs produce actionable failure and are not silently dropped, joined away, or converted to valid zero |
| Non-converged timestep persistence | Result-semantic risk identified in the functional map | Step 6; Debugging; Testing | Failed solves are distinguishable from genuine zero results; downstream consumers preserve failure status |
| Decluttering candidates `GRID-D01`–`GRID-D10` | Classified in the functional map; no deletion authorized | Decluttering | Candidate-specific dependency checks and baseline preservation tests in `functional-map.md` |
| GRID plotting/REPORT ownership | Preserved pending centralized review | Steps 9–10 | Ownership and persisted-output contracts reconciled without removing required GRID result consumers |

**Step 4 gate: CONDITIONALLY COMPLETE — confirmed by GRID researcher Giulia
Giacomini on 2026-12-23.** The active GRID
calculations are reconstructed and code-traceable. The gate is conditional
because the unresolved interface semantics and intended violation criteria
block full scientific validation and later correction decisions, but do not
prevent documenting the implemented model. Human researcher/coordinator
review has confirmed that these known items do not block Step 4 completion.
No source intervention is authorized by this artifact.

Step 5 supersedes the original Step 4 disposition where later evidence is
available. `GRID-O01`–`GRID-O04`, `GRID-O06`, and `GRID-O08` are resolved for
Step 5 with implementation/runtime/decluttering/regression work assigned in
Section 11.2. `GRID-O05` and `GRID-O07` are classified for later
interface/functional verification and debugging/testing. No Step 5 assessment
item remains open. Centralized interface conclusions remain subject to Steps
9–10.

### Required human decisions before dependent interventions

1. ENERGY and GRID owners verify the resolved `GRID-O04` sign convention
   through the deferred active-boundary trace (`INT-07`); they do not redefine
   the code-traceable `Eprel - Eimm` convention.
2. The coordinator and section owners resolve `GRID-O05` by defining the
   scenario/POD identity evidence and fail-fast validator required by
   `GRID-REQ-02` and `GRID-REQ-03` (`INT-12`).
3. The GRID debugging/testing owners implement and verify the resolved
   `GRID-O03` scenario-defined criteria and `GRID-O07` reporting contract,
   including correction of the confirmed 630 kVA/MVA transformer discrepancy.
4. The GRID debugging/testing owners implement and verify the resolved
   `GRID-O06` requirement that `config.yml:delta_t` controls execution. No
   pandapower exception is currently justified.
5. The testing owner preserves the resolved `GRID-O01` signed net-load
   equivalence fixture. The coordinator approves the already assessed
   `GRID-O02` user-data contract before its later validator is accepted.
6. The decluttering owner executes the resolved `GRID-O08` removal candidate
   only after confirming no external dependency and preserving the separate
   general voltage/thermal reporting path.

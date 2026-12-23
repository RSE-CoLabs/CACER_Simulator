# GRID Scientific Model Specification

| Field | Value |
|---|---|
| Section / scope | `GRID` - network construction, exchange-profile conversion, AC power flow, violation helpers, and result persistence |
| Audit step(s) | Step 4: Scientific and Mathematical Model Reconstruction |
| Owner / reviewer | Giulia Giacomini; ENERGY owner and audit coordinator required for `INT-07`/`INT-12` |
| Source baseline | Git commit `da272a2823f97bb11daaa7280a219deb690bc5cf`; worktree clean |
| Environment | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; `config.yml`; `files\grid\0. input_data\example_network.xlsx`; generated annual grid artifacts |
| Artifact status | Reviewed; Step 4 confirmed `CONDITIONALLY COMPLETE` by Giulia Giacomini on 2026-12-23 |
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
| `GRID-M04` | Limit/violation screening helpers | Screen saved voltage and loading series against code-defined thresholds | `bus_voltage_violations_analysis()`, `line_loading_issue_analysis()`, `trafo_loading_issue_analysis()`, `SSVV_check()`, `RVC_check()`, `thermal_limits_check()` |

The approved baseline uses a companion 59-POD network scenario. The active
GRID path is downstream of an ENERGY exchange CSV, but
`initialize_load_flow_simulator()` currently regenerates upstream scenario
data. Exact scenario identity, exchange sign, and end-to-end equivalence with
the canonical two-user CACER scenario remain interface questions `INT-07` and
`INT-12`, not assumptions of this reconstruction.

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
* `SSVV_check()` uses a $\pm10\%$ voltage band and permits at most 5% of
  intervals outside the band, but returns after evaluating the first column.
* `RVC_check()` calculates
  $\Delta V_{i,t}/V_{i,t-1}$ and rejects positive changes above 5%; negative
  changes are not tested, and the function also returns after the first
  column.
* `thermal_limits_check()` combines the `>100%` line and transformer checks.

These are screening rules implemented by the repository, not yet verified
against an approved grid-code source. `preliminar_check_hc_analysis_TS()`
expects a nested month/day-type result structure that is not produced by the
active annual `build_result_dataframes()` path; its reachability and baseline
status remain unresolved.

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
| Timestep control | `GRID-REQ-06`: configured `delta_t` controls GRID unless dependency requires otherwise | Active solver fixes `"1H"` | Open whether this is an intentional pandapower limitation; requires targeted verification |
| Power-flow theory | AC Newton-Raphson load flow | `pandapower.runpp(algorithm="nr")` | Verified correspondence at API level; dependency version/source formulation is not a documented project provenance |
| Violation thresholds | Approved grid-code requirements | Repository thresholds only; no cited standard found | OPEN: intended limits and hosting-capacity scope require researcher/coordinator confirmation |

The pandapower documentation URL embedded in
`4. Tutorial_power_flow_simulator.ipynb` is a **potential reference**, not
documented historical provenance for the repository's model. No original
source for the example network workbook was identified.

## 8. Input Data Register

| ID | Input | Repository source | Quantity / resolution | Transformation | Provenance and suitability |
|---|---|---|---|---|---|
| `GRID-IN-01` | Network topology and element parameters | `files\grid\0. input_data\example_network.xlsx` | Static electrical parameters; workbook sheets for buses, grid, branches, switches, loads, optional generators | Parsed into pandapower tables by `Functions_Grid_Simulator_1.py` | Repository source known; original engineering provenance unknown |
| `GRID-IN-02` | POD/user exchange profile | ENERGY output `files\energy\user_type_energy_exchange.csv` | Timestep energy in kWh under `GRID-REQ-01`; baseline resampled hourly | Datetime selection, sum resampling, POD mapping, kWh -> MW/Mvar | Producer calculation, sign convention, and scenario identity require joint ENERGY-GRID review |
| `GRID-IN-03` | Configuration | `config.yml` | Start year, `delta_t=15Min`, filenames and result paths | `load_configuration()` reads YAML; solver currently uses fixed `"1H"` | Configuration provenance is repository-local; timestep discrepancy remains OPEN |

## 9. Step 4 checklist and exit gate

| Check | Status | Evidence / limitation |
|---|---|---|
| Scientific calculations and contributing functions identified | PASS | `GRID-M01`–`GRID-M04`; active functions mapped above |
| Implemented equations reconstructed with variables, units, and time conventions | PASS | Sections 2–5; source revision recorded in header |
| Numerical methods, initial/boundary conditions, and assumptions documented | PASS | Newton-Raphson API settings, initialization, convergence handling, fixed line/tap assumptions documented |
| Equation-to-function mapping completed | PASS | Section 6 |
| Intended requirements reviewed and separated from code observations | PASS | `GRID-REQ-01`–`GRID-REQ-07` in the functional map and Section 7 |
| Theoretical references classified | OPEN | See `GRID-O01`–`GRID-O03`: solver correspondence, network provenance, and violation-limit authority are not established |
| Significant ambiguities resolved or recorded | OPEN | See `GRID-O04`–`GRID-O08`: exchange sign, scenario-validation evidence, timestep propagation, threshold applicability, and hosting-capacity reachability remain open |

### 9.1 Detailed OPEN-item register

#### `GRID-O01` — AC power-flow theoretical correspondence

| Field | Detail |
|---|---|
| Why this is not `PASS` | The code clearly delegates the solve to `pandapower.runpp(algorithm="nr")`, but the audit has not yet matched the installed pandapower version's complete formulation, bus conventions, transformer model, convergence criterion, and result signs to an authoritative technical source. The notebook URL is documentation guidance, not evidence that the project selected or validated a particular formulation. |
| Evidence currently available | `run_single_power_flow()` supplies the Newton-Raphson method, initialization, tolerance, iteration limit, and recycling options. The annual baseline converged, but convergence only demonstrates numerical completion for that dataset. |
| Missing evidence | Installed pandapower version; version-matched documentation or publication; explicit comparison of the dependency's equations and sign conventions with the GRID use case. |
| Potential impact | A mistaken interpretation of pandapower input or result signs could affect exchange, loss, and violation interpretation even though the solver converges. |
| Blocking scope | Blocks a claim of **verified theoretical correspondence**. It does not block the code-level reconstruction or description of the dependency call. |
| Owner / closure condition | GRID researcher: identify the installed version and verify the relevant AC power-flow, element, and sign conventions against its authoritative documentation. |

#### `GRID-O02` — Example-network engineering provenance

| Field | Detail |
|---|---|
| Why this is not `PASS` | The workbook location and its transformation into pandapower tables are known, but its original network, engineering source, parameter derivation, and intended representativeness are undocumented. |
| Evidence currently available | `example_network.xlsx` supplies 56 buses, one external grid, one transformer, 52 retained lines, 59 loads, switches, voltage bounds, impedances, ratings, and power factors. The baseline network is executable. |
| Missing evidence | Original provider or publication; whether the topology is measured, synthetic, or adapted; voltage level and equipment-rating validation; rationale for the fixed 1 km line treatment. |
| Potential impact | The model can be reconstructed, but results cannot yet be claimed representative of a real or defined class of distribution network. Parameter errors or synthetic assumptions could dominate voltage and loading conclusions. |
| Blocking scope | Does not block Step 4 reconstruction. It blocks provenance claims and later scientific suitability conclusions in Step 5. |
| Owner / closure condition | GRID researcher or data owner: provide the network source and parameter documentation, or explicitly classify the workbook as a synthetic example with stated applicability limits. |

#### `GRID-O03` — Authority for voltage and thermal criteria

| Field | Detail |
|---|---|
| Why this is not `PASS` | The repository implements several different thresholds—0.95/1.05 p.u., ±10%, 5% rapid change, 60% line `max_loading_percent`, and post-processing at 100%—without a cited grid code or approved project requirement connecting each threshold to its intended use. |
| Evidence currently available | The predicates and thresholds are directly traceable to `Functions_Grid_Simulator_1.py` and `Functions_Grid_Simulator_2.py`. |
| Missing evidence | Applicable jurisdiction/grid-code edition; whether each threshold is a statutory limit, planning margin, hosting-capacity criterion, or exploratory visualization setting; required duration and aggregation rules. |
| Potential impact | The same electrical results may be classified differently depending on which threshold is authoritative. A violation report could therefore overstate or understate network compliance. |
| Blocking scope | Blocks scientific validation of the violation classifications, not reconstruction of their implemented predicates. |
| Owner / closure condition | Responsible GRID researcher/coordinator: cite and approve the applicable criteria, assign each helper to a defined purpose, and classify obsolete or exploratory thresholds separately. |

#### `GRID-O04` — ENERGY exchange meaning and sign convention

| Field | Detail |
|---|---|
| Why this is not `PASS` | `GRID-REQ-01` establishes that the input is energy per timestep in kWh, but the inspected GRID code and artifacts do not independently establish whether positive CSV values mean withdrawal, injection, or another net-exchange convention. The tutorial describes the difference between injection and withdrawal without defining the algebraic order unambiguously. |
| Evidence currently available | GRID sums the values, converts them directly to `network.load["p_mw"]`, and derives reactive power with the same sign. Pandapower loads use the consumer convention. The baseline contains both positive and negative values. |
| Missing evidence | ENERGY producer equation for the exported column; an owner-confirmed sign definition; one traced POD/timestamp showing source load/generation, exported exchange, mapped GRID load, and external-grid response. |
| Potential impact | A reversed sign would exchange consumption and generation, altering voltage, line loading, losses, and external-grid direction while still permitting numerical convergence. |
| Blocking scope | Blocks validation of `INT-07`, physical interpretation of all power-flow results, and any sign-sensitive intervention. |
| Owner / closure condition | ENERGY and GRID owners jointly define the sign convention and verify it through a traceable example at the producer-consumer boundary. |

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
| Why this is not `PASS` | `GRID-REQ-06` says `config.yml:delta_t` should control GRID unless a verified pandapower limitation requires otherwise. The active call relies on the `"1H"` default instead of propagating the configured `15Min`, and no pandapower limitation has been documented. |
| Evidence currently available | `load_time_series()` can accept another resampling interval and derives the MW conversion from actual timestamp spacing. `load_flow_simulator()` calls it without an interval. |
| Missing evidence | Confirmation that pandapower can execute at the configured interval; intended treatment when source and target resolutions differ; boundary rules for incomplete bins, duplicate timestamps, and missing intervals. |
| Potential impact | Hourly summation and averaging-equivalent conversion remove intra-hour extrema. This can suppress voltage or thermal peaks that a 15-minute simulation would expose. |
| Blocking scope | Blocks acceptance of the temporal formulation and comparison with the 15-minute CACER baseline. It does not block documenting the current hourly calculation. |
| Owner / closure condition | GRID researcher: verify dependency capability, confirm the approved interval policy, and define expected timestamp and aggregation behavior. |

#### `GRID-O07` — Applicability of implemented violation helpers

| Field | Detail |
|---|---|
| Why this is not `PASS` | In addition to missing threshold provenance (`GRID-O03`), `SSVV_check()`, `RVC_check()`, and `check_overloading()` return during the first column iteration. Their implemented result therefore describes only the first bus/element rather than the complete network. `RVC_check()` also tests only positive changes. Step 4 records these operations but does not yet determine the accepted scientific rule. |
| Evidence currently available | Direct source reconstruction of the loops, return placement, and one-sided comparison. |
| Missing evidence | Intended all-element aggregation; whether rapid change must use absolute magnitude; whether these helpers remain required under `GRID-REQ-07`; authoritative acceptance criteria. |
| Potential impact | Later buses, lines, or transformers can violate limits without affecting the Boolean result. Negative rapid voltage changes can be omitted. |
| Blocking scope | Blocks treating these helpers as validated network-wide compliance checks. General voltage/thermal result reporting remains in scope and must be preserved. |
| Owner / closure condition | GRID researcher confirms the intended rule and scope; later Step 6 verifies representative multi-element cases. Any correction remains deferred to an approved debugging phase. |

#### `GRID-O08` — Hosting-capacity path and result-shape compatibility

| Field | Detail |
|---|---|
| Why this is not `PASS` | `preliminar_check_hc_analysis_TS()` expects results nested by month and day type, whereas the active annual solver returns a flat dictionary of timestamp-indexed DataFrames. No active adapter or demonstrated caller establishes that the helper can consume current outputs. |
| Evidence currently available | Static comparison of the helper's indexing with `build_result_dataframes()` output; the annual baseline confirms only the flat result shape. |
| Missing evidence | An active caller, transformation step, or historical artifact producing the nested structure; a scope decision on whether hosting-capacity screening belongs to the minimum GRID baseline. |
| Potential impact | Invoking the helper on current annual results would not represent the documented active solver output and may fail before applying its scientific checks. |
| Blocking scope | Blocks reconstruction of hosting-capacity screening as an active verified path. It does not block the annual power-flow model. |
| Owner / closure condition | GRID researcher/coordinator decides whether the path is retained for later assessment or treated separately from the required general voltage/thermal reporting. |

**Step 4 gate: CONDITIONALLY COMPLETE — confirmed by GRID researcher Giulia
Giacomini on 2026-12-23.** The active GRID
calculations are reconstructed and code-traceable. The gate is conditional
because the unresolved interface semantics and intended violation criteria
block full scientific validation and later correction decisions, but do not
prevent documenting the implemented model. Human researcher/coordinator
review has confirmed that these known items do not block Step 4 completion.
No source intervention is authorized by this artifact.

The OPEN items are carried forward rather than requiring further Step 4
clarification. `GRID-O01`–`GRID-O03` first inform the Step 5 scientific and
input-data assessment; `GRID-O04`–`GRID-O06` require later interface review,
debugging, and testing; `GRID-O07` requires later functional verification and
debugging/testing; and `GRID-O08` requires a Step 5 scope/applicability
assessment before any later decluttering decision. Centralized interface
conclusions remain subject to Steps 9–10.

### Required human decisions before dependent interventions

1. ENERGY and GRID owners resolve `GRID-O04` by establishing and tracing the
   exchange sign convention (`INT-07`).
2. The coordinator and section owners resolve `GRID-O05` by defining the
   scenario/POD identity evidence and fail-fast validator required by
   `GRID-REQ-02` and `GRID-REQ-03` (`INT-12`).
3. The responsible researcher resolves `GRID-O03` and `GRID-O07` by approving
   authoritative voltage, rapid-change, and thermal criteria and the required
   network-wide aggregation.
4. The GRID owner resolves `GRID-O06` by propagating the approved configured
   timestep in the later authorized debugging phase, unless a documented
   pandapower limitation justifies another policy.
5. The data owner and GRID researcher address `GRID-O01` and `GRID-O02` with
   version-matched solver references and network provenance/applicability.
6. The coordinator resolves `GRID-O08` by deciding the hosting-capacity path's
   scope separately from required general voltage/thermal reporting.

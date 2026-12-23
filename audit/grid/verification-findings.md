# GRID Verification and Findings Register

| Field            | Value                                                                                                                                                                                |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Section / scope  | `GRID` - implementation and functional verification of network construction, exchange-profile conversion, sequential power flow, result persistence, and general violation helpers |
| Audit step(s)    | Steps 6–7: Implementation and Functional Verification; Issue Identification and Classification                                                                                      |
| Owner / reviewer | Giulia Giacomini; ENERGY owner and audit coordinator required for `INT-07` and `INT-12`                                                                                          |
| Source baseline  | Git commit `5720e3b551add7195116ed74a296ea5acfcf7009`; local pre-existing changes are unrelated generated Python bytecode under `files/energy/input/DSM_optimizer/__pycache__/`  |
| Environment      | Windows; `.venv\Scripts\python.exe`; Python 3.11.9; pandapower 3.3.2; `config.yml`; `files\grid\0. input_data\example_network.xlsx`; generated annual GRID artifacts           |
| Artifact status | Reviewed; Steps 6–7 gates confirmed by responsible GRID researcher Giulia Giacomini on 2026-12-23 |
| Last updated     | 2026-12-23                                                                                                                                                                           |

This artifact records targeted diagnostics only. No simulator source code was
modified. The execution and data-flow inventory remains in the
[GRID functional map](functional-map.md); equations, assumptions, and model
quality remain in the [GRID scientific model specification](scientific-models.md).

## 1. Verification register

| ID           | Checked behavior                                                                                | Independent expected result / tolerance                                                                                                                                                                                                           | Observed result                                                                                                                                                                                                                                                                                 | Evidence and status                                                                                                                                                                                                                                                                                                   |
| ------------ | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GRID-T01` | Profile aggregation and energy conversion in `load_time_series()` / `preprocess_profiles()` | `config.yml:delta_t` is `15Min`; a 15-minute `1 kWh` value converts to `0.004 MW`; positive and negative values retain their signs; reactive power retains the same sign; annual sum is preserved to numerical precision (`<=1e-9 kWh`) | Default solver input was `(8760, 59)` hourly rows, while explicit `15Min` input was `(35040, 59)`. Annual energy difference was `1.7553247744217515e-10 kWh`; synthetic outputs were `+0.004 MW`, `-0.004 MW`, `+0.0013147364207154529 Mvar`, and `-0.0013147364207154529 Mvar` | Exact diagnostic command and output in Section 2. `PASS` for conversion and aggregation invariant; `ISSUE` for the active solver's fixed hourly selection is `GRID-F01`.                                                                                                                                        |
| `GRID-T02` | Short configured-resolution sequential AC power flow through `run_time_series_pf()`           | Two configured 15-minute snapshots should execute, converge, populate all bus rows, and preserve the expected result shape                                                                                                                        | Two rows executed; zero non-converged timesteps; `bus_vm` shape `(2, 56)`; zero result rows `0`; voltage range `0.9913603067398071` to `1.0` p.u.                                                                                                                                     | Exact diagnostic command and output in Section 2. `PASS` for the exercised principal solver path. This does not establish annual 15-minute coverage or transformer-rating validity.                                                                                                                                 |
| `GRID-T03` | Signed withdrawal/injection boundary conversion                                                 | A positive withdrawal and negative injection supplied as timestep energy must become respectively positive and negative signed load power, with matching reactive signs for the scalar power factor                                               | Observed exactly `+0.004 MW` and `-0.004 MW`; reactive values had opposite signs with equal magnitude in the synthetic fixture                                                                                                                                                              | Exact diagnostic command and output in Section 2. `PASS` for the GRID conversion operation; the live ENERGY export-to-GRID producer-consumer trace remains `OPEN` under `GRID-F02` / `INT-07`.                                                                                                                |
| `GRID-T04` | Missing POD and NaN handling in `preprocess_profiles()`                                       | Missing columns and NaN profile values must fail explicitly or remain distinguishable as invalid input; they must not silently become valid zero consumption                                                                                      | Missing-POD warning was printed, but the returned matrices contained `3` NaN cells after join/reindex; no exception or invalid-input status was produced                                                                                                                                      | Exact diagnostic command and output in Section 2; source mapping in `src/Functions_Grid_Simulator_2.py:470-518`. `ISSUE` (`GRID-F03`, data/functional).                                                                                                                                                         |
| `GRID-T05` | Failed-timestep result persistence in `run_time_series_pf()`                                  | A non-converged solve must be distinguishable from a genuine all-zero result and must carry explicit status for downstream consumers                                                                                                              | Forced `pp.LoadflowNotConverged` produced a warning and returned all-zero bus/load rows; no failure mask or status is persisted                                                                                                                                                               | Exact diagnostic command and output in Section 2; source mapping in `src/Functions_Grid_Simulator_2.py:710-747`. `ISSUE` (`GRID-F04`, functional/integration). The forced exception tests handling semantics, not physical convergence.                                                                         |
| `GRID-T06` | General voltage, line-loading, and transformer-loading helper selection                         | No-violation inputs return empty selections; every element exceeding the implemented threshold is selected, including multiple columns                                                                                                            | No-violation outputs had zero selected columns. One violating bus, line, and transformer was selected; exact returned labels were `bad`.                                                                                                                                                      | Exact diagnostic command and output in Section 2; source mapping in `src/Functions_Grid_Simulator_2.py:18-81`. `PASS` for current predicates. Generic user-scenario acceptance remains `OPEN` because voltage limits are hardcoded and scenario-defined limits are not passed into the helpers (`GRID-O07`).  |
| `GRID-T07` | Static code path for scenario identity and upstream reuse                                       | GRID must consume the active CACER scenario outputs, reject scenario mismatch, and not rerun PV, LOAD, HVAC, BESS, or exchange calculations                                                                                                       | `initialize_load_flow_simulator()` calls calendar/registry generation, load, PV/ENERGY, and exchange-export functions; no scenario-identity validator is present before the active solver path                                                                                                | Source evidence in `src/Functions_Grid_Simulator_2.py:923-1005`, and requirements `GRID-REQ-02`–`GRID-REQ-04` in [functional-map.md](functional-map.md). `ISSUE` (`GRID-F02`, integration/orchestration), with live producer-consumer confirmation and identity contract assigned to `INT-07`/`INT-12`. |
| `GRID-T08` | Transformer rating used by network construction and loading results                             | The approved baseline transformer rating is `0.63 MVA` (630 kVA), so `sn_mva` and derived loading must use that unit value                                                                                                                    | The workbook/code path passes `Snom [MVA]=630` directly to `sn_mva`; current transformer loading is therefore not valid for the approved rating                                                                                                                                             | Source evidence in `src/Functions_Grid_Simulator_1.py:139-169`, workbook `files\grid\0. input_data\example_network.xlsx`, and `GRID-O03`. `ISSUE` (`GRID-F05`, data/scientific). No source correction is made in Step 6.                                                                                    |

### 1.1 Open verification items

The IDs below link to the unique finding records in Section 3; they do not
define additional findings.

| Linked finding | Missing evidence | Potential impact | Owner / blocking scope |
|---|---|---|---|
| `GRID-F02` | A coordinated trace from the active ENERGY export through the actual CSV and an approved canonical scenario/run identity contract | A numerically converged result could represent the wrong scenario or POD set | ENERGY + GRID owners and coordinator; blocks integration compliance and acceptance of scenario-mismatch handling, but not isolated GRID conversion checks |
| `GRID-F04` | A real non-converging network/input case and an approved downstream consumer contract for failure status | The forced diagnostic proves persistence semantics, but not which physical cases fail or how REPORT must consume failure metadata | GRID + REPORT owners; blocks acceptance of failure reporting, not confirmation of the current zero-row persistence defect |
| `GRID-F06` | A coordinated producer-to-consumer trace through GRID conversion and external-grid direction for both withdrawal and injection | A producer-side sign transformation could reverse the physical interpretation while the local GRID conversion still passes | ENERGY + GRID owners and coordinator; blocks closure of `INT-07` and end-to-end sign acceptance, but not the isolated signed-conversion result |
| `GRID-F07` | Verification with alternate per-bus voltage bounds and asset ratings, including corrected transformer units | Current helper results may be correct only for the example workbook's duplicated `0.95/1.05` limits and `>100%` loading policy | GRID + REPORT owners and coordinator; blocks generic user-scenario reporting acceptance, but not the verified baseline predicate behavior |

## 2. Executed diagnostic evidence

### `GRID-T01`, `GRID-T03`, `GRID-T04`, `GRID-T05`, `GRID-T06`

Command, run from the repository root:

```powershell
@'
import io
import contextlib
import numpy as np
import pandas as pd
from src import Functions_Grid_Simulator_2 as grid
from src.Functions_Grid_Simulator_1 import load_network

config = grid.load_configuration()
network = load_network("example")
hourly = grid.load_time_series(config)
quarter = grid.load_time_series(config, "15Min")
print("CONFIG delta_t=", config["delta_t"])
print("DEFAULT profile shape=", hourly.shape, "first=", hourly.index[0], "last=", hourly.index[-1])
print("CONFIGURED profile shape=", quarter.shape, "first=", quarter.index[0], "last=", quarter.index[-1])
print("ENERGY conservation max_abs_kWh=", float((hourly.sum() - quarter.sum()).abs().max()))

pods = list(pd.read_excel(config["filename_data"], sheet_name="load").dropna(subset=["id_pod"])["id_pod"])
idx = pd.date_range("2026-01-01", periods=2, freq="15min")
synthetic = pd.DataFrame(0.0, index=idx, columns=pods)
synthetic.iloc[0, 0] = 1.0
synthetic.iloc[0, 1] = -1.0
synthetic.iloc[1, 0] = 1.0
synthetic.iloc[1, 1] = -1.0
p, q = grid.preprocess_profiles(config, network, synthetic)
name_by_pod = pd.read_excel(config["filename_data"], sheet_name="load").set_index("id_pod")["name"]
positive_name = name_by_pod.loc[pods[0]]
negative_name = name_by_pod.loc[pods[1]]
print("SIGNED expected_MW=", 1.0 / (0.25 * 1000), "observed_positive_MW=", float(p.loc[positive_name].iloc[0]), "observed_negative_MW=", float(p.loc[negative_name].iloc[0]))
print("SIGNED q_positive=", float(q.loc[positive_name].iloc[0]), "q_negative=", float(q.loc[negative_name].iloc[0]))

missing = synthetic.drop(columns=[pods[0]]).copy()
missing.iloc[0, 0] = np.nan
with contextlib.redirect_stdout(io.StringIO()) as captured:
    missing_p, missing_q = grid.preprocess_profiles(config, network, missing)
print("MISSING warning_present=", "WARNING: Missing PODs" in captured.getvalue(), "nan_cells=", int(missing_p.isna().sum().sum()))

original_runpp = grid.pp.runpp
def forced_failure(**kwargs):
    raise grid.pp.LoadflowNotConverged("forced diagnostic failure")
grid.pp.runpp = forced_failure
buffers = grid.initialize_result_buffers(network, 1)
with contextlib.redirect_stdout(io.StringIO()) as captured:
    returned = grid.run_time_series_pf(network, pd.DatetimeIndex([idx[0]]), p.iloc[:, :1], q.iloc[:, :1], buffers)
grid.pp.runpp = original_runpp
print("FORCED failure zero_bus_row=", bool(np.all(returned["bus_vm"][0] == 0)), "zero_load_row=", bool(np.all(returned["load_p"][0] == 0)), "message_present=", "not converged" in captured.getvalue().lower())

bus = pd.DataFrame({"ok": [1.0, 1.0], "bad": [0.94, 1.06]})
line = pd.DataFrame({"ok": [100.0, 99.0], "bad": [101.0, 102.0]})
trafo = pd.DataFrame({"ok": [100.0, 99.0], "bad": [101.0, 102.0]})
no_bus = grid.bus_voltage_violations_analysis(pd.DataFrame({"ok": [0.99, 1.01]}))
no_line = grid.line_loading_issue_analysis(pd.DataFrame({"ok": [100.0, 99.0]}))
no_trafo = grid.trafo_loading_issue_analysis(pd.DataFrame({"ok": [100.0, 99.0]}))
bad_bus = grid.bus_voltage_violations_analysis(bus)
bad_line = grid.line_loading_issue_analysis(line)
bad_trafo = grid.trafo_loading_issue_analysis(trafo)
print("REPORT no_violation_shapes=", no_bus.shape, no_line.shape, no_trafo.shape)
print("REPORT violation_columns=", list(bad_bus["index"]), list(bad_line.columns), list(bad_trafo.columns))
'@ | .venv\Scripts\python.exe -
```

Observed output:

```text
CONFIG delta_t= 15Min
DEFAULT profile shape= (8760, 59) first= 2026-01-01 00:00:00 last= 2026-12-31 23:00:00
CONFIGURED profile shape= (35040, 59) first= 2026-01-01 00:00:00 last= 2026-12-31 23:45:00
ENERGY conservation max_abs_kWh= 1.7553247744217515e-10
SIGNED expected_MW= 0.004 observed_positive_MW= 0.004 observed_negative_MW= -0.004
SIGNED q_positive= 0.0013147364207154529 q_negative= -0.0013147364207154529
MISSING warning_present= True nan_cells= 3
FORCED failure zero_bus_row= True zero_load_row= True message_present= True
REPORT no_violation_shapes= (0, 3) (2, 0) (2, 0)
REPORT violation_columns= ['bad'] ['bad'] ['bad']
```

The progress-bar and informational network-construction output are omitted
from the excerpt because they do not affect the measured values.

### `GRID-T02`

Command, run from the repository root:

```powershell
@'
from src import Functions_Grid_Simulator_2 as grid
from src.Functions_Grid_Simulator_1 import load_network

config = grid.load_configuration()
network = load_network("example")
data = grid.load_time_series(config, config["delta_t"])
df_p, df_q = grid.preprocess_profiles(config, network, data)
buffers = grid.initialize_result_buffers(network, 2)
returned = grid.run_time_series_pf(network, data.index[:2], df_p.iloc[:, :2], df_q.iloc[:, :2], buffers)
print("15MIN run rows=", len(data.index[:2]), "bus_vm_shape=", returned["bus_vm"].shape, "zero_rows=", int((returned["bus_vm"].sum(axis=1) == 0).sum()))
print("15MIN vm_range=", float(returned["bus_vm"].min()), float(returned["bus_vm"].max()))
'@ | .venv\Scripts\python.exe -
```

Observed output:

```text
15MIN run rows= 2 bus_vm_shape= (2, 56) zero_rows= 0
15MIN vm_range= 0.9913603067398071 1.0
```

The solver printed `Number of timestep without convergence: 0`.



## 3. Issue register

| ID / status | Location / scope | Expected / observed | Evidence and alternative explanation checked | Classification / severity / confidence | Impact / next action |
|---|---|---|---|---|---|
| `GRID-F01` — confirmed defect; `ISSUE` | `src/Functions_Grid_Simulator_2.py`, `load_flow_simulator()`; configured GRID execution | Expected: `config.yml:delta_t` controls the time series. Observed: `load_time_series(config)` uses its default `"1H"` despite `delta_t: "15Min"` | `GRID-T01` shows explicit 15-minute input shape and conservation; `GRID-T02` demonstrates pandapower executes it. The plausible dependency limitation was rejected by runtime evidence | Functional; high severity; high confidence | Intra-hour extrema and timestamp coverage are discarded. Debugging must propagate the configured interval; testing must cover complete 15-minute and supported hourly runs |
| `GRID-F02` — confirmed integration discrepancy with open boundary evidence; `ISSUE` / `OPEN` boundary item | `initialize_load_flow_simulator()` and ENERGY-to-GRID interface | Expected: active CACER scenario/output is consumed once, mismatch fails before power flow. Observed: initializer regenerates upstream data for a companion 59-POD scenario and no identity validator exists | Code path and researcher requirements are decisive for the orchestration discrepancy. The actual producer-consumer sign/direction trace and canonical identity fields remain unverified, so no stronger interface conclusion is claimed | Integration/orchestration; high severity; high confidence for rerun discrepancy, low confidence for unresolved live boundary semantics | Wrong-scenario or wrong-POD results can converge and appear valid. ENERGY/GRID/coordinator must define and execute `INT-07`/`INT-12` verification before correction acceptance |
| `GRID-F03` — confirmed defect; `ISSUE` | `preprocess_profiles()` missing-column, join, reindex, and NaN handling | Expected: invalid/missing data is rejected or explicitly marked. Observed: warning plus NaN-containing matrices (`3` cells) are returned | `GRID-T04` supplies a synthetic missing-column and NaN input; zero is not substituted, but the active solver has no explicit guard before assignment | Data/functional; medium severity; high confidence | NaNs can reach pandapower or result in obscure failure. Add a later fail-fast validation and test missing timestamps, PODs, duplicates, and NaNs |
| `GRID-F04` — confirmed defect; `ISSUE` | `run_time_series_pf()` failure handling and persisted result buffers | Expected: failed solves are distinguishable from genuine zero results. Observed: failed row remains all zero and only a printed warning/count records failure | `GRID-T05` forces the exact caught exception and observes zero bus/load rows. A real physical non-convergence case was not needed to establish the persistence behavior | Functional/integration; medium severity; high confidence for persistence behavior | Downstream reports may interpret failed rows as valid zero measurements. Define failure metadata/status and test downstream consumers |
| `GRID-F05` — confirmed data/scientific defect; `ISSUE` | `create_trafos()` and baseline workbook transformer rating | Expected: approved baseline rating `630 kVA = 0.63 MVA`. Observed: workbook value `630` is passed as `sn_mva=630` | Direct workbook/code evidence; not a pandapower limitation. Existing baseline convergence does not validate the rating because loading is normalized against the erroneous rating | Scientific/data; high severity; high confidence | Transformer loading and related thermal conclusions are invalid. Correct and regression-test in a later authorized debugging phase |
| `GRID-F06` — suspected/blocked interface anomaly; `OPEN` | Active ENERGY export semantics and external-grid direction | Expected: representative positive withdrawal and negative injection preserve physical direction end-to-end. Observed: isolated GRID conversion passes, but the live ENERGY producer-consumer path was not rerun/independently traced in this step | `GRID-T03` rejects a local conversion defect but cannot prove producer semantics or external-grid direction; the alternative explanation (producer-side sign transformation) remains unresolved | Integration/scientific; high severity; low confidence pending boundary trace | Blocks closure of `INT-07` and integration acceptance only. Joint ENERGY/GRID verification is required |
| `GRID-F07` — known limitation; `OPEN` for generic acceptance | General violation helpers | Expected: reporting uses validated scenario-defined bus and asset limits. Observed: current predicates select all violating columns correctly for the hardcoded `0.95/1.05` and `>100%` rules, but do not accept scenario-specific limits | `GRID-T06` verifies selection/no-selection behavior. It does not establish that hardcoded thresholds are valid for arbitrary user networks; `GRID-O07` records this limitation | Functional/scientific; medium severity; high confidence as a limitation | Preserve current helpers for the baseline pending human decision; later debugging/testing must align them with scenario limits and corrected ratings |

## 4. Deferred systematic tests

These are defined for the later Testing phase, not implemented as a full suite
during this audit:

| ID           | Test objective                                    | Acceptance criteria                                                                                                                                                                 |
| ------------ | ------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GRID-T09` | Complete configured 15-minute execution           | 35,040 timestamps, complete result index, zero unexplained non-convergence, preserved annual energy, correct extrema, and result schema                                             |
| `GRID-T10` | Supported hourly regression                       | 8,760 complete timestamps with the same unit/sign and schema invariants; differences from 15-minute extrema are reported rather than silently treated as equivalent                 |
| `GRID-T11` | Active ENERGY-GRID sign and direction             | Positive withdrawal increases grid withdrawal and negative injection reverses it in a minimal independently calculated fixture; both producer and consumer owners approve the trace |
| `GRID-T12` | Scenario identity and POD mapping                 | Missing, extra, duplicate, reordered, and mismatched PODs fail before `runpp()` with actionable identifiers; active outputs are consumed without rerunning upstream models        |
| `GRID-T13` | Missing and malformed profile data                | NaNs, missing timestamps, duplicate timestamps, incomplete annual coverage, and missing/extra PODs are rejected with explicit diagnostics                                           |
| `GRID-T14` | Non-convergence semantics                         | Failed timesteps carry explicit status/mask and cannot be confused with valid zero results by REPORT or downstream persistence                                                      |
| `GRID-T15` | Scenario-defined violation reporting              | Alternate bus bounds and asset ratings, exact threshold boundaries, multiple violations, and corrected `0.63 MVA` transformer rating produce expected selections and extrema      |
| `GRID-T16` | Signed-load versus split load/`sgen` regression | Accepted balanced constant-PQ equivalence remains within the previously approved numerical tolerance for mixed withdrawal/injection fixtures                                        |

## 5. Step 6 checklist and exit gate

| Check                                                                                                          | Status                  | Evidence / limitation                                                                                                                                                                      |
| -------------------------------------------------------------------------------------------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Code operations compared with equations, units, signs, indices, timestep factors, aggregation, and constraints | `PASS` with `ISSUE` | `GRID-T01` and `GRID-T03` verify conversion/sign operations; `GRID-F01` records the active timestep discrepancy                                                                      |
| Input parsing, preprocessing, missing values, output meaning, and temporal alignment examined                  | `ISSUE`               | `GRID-T01` and `GRID-T04` cover temporal aggregation and invalid-input behavior; missing/NaN handling is unsafe (`GRID-F03`)                                                         |
| Principal execution paths and required alternative modes examined                                              | `PASS` with `OPEN`  | `GRID-T02` exercises the configured-resolution solver path; annual baseline evidence is retained in `reference-baseline.md`; live ENERGY integration and scenario identity remain open |
| Critical calculations have independent expected results/invariants                                             | `PASS`                | Energy conservation, signed kWh-to-MW conversion, reactive sign preservation, result shape, and violation selection have explicit expected values                                          |
| Targeted diagnostics run with exact commands and observed output preserved                                     | `PASS`                | Section 2 records both commands, inputs, outputs, and environment                                                                                                                          |
| Suspected defects confirmed, disproved, or explicitly pending                                                  | `PASS`                | Confirmed issues are `GRID-F01`/`GRID-F03`/`GRID-F04`/`GRID-F05`; interface and generic-limit conclusions remain explicitly `OPEN`                                                              |
| Later systematic tests defined without implementing a full suite                                               | `PASS`                | Section 4 defines `GRID-T09`–`GRID-T16`                                                                                                                                               |
| Cross-section discrepancies flagged for centralized review                                                     | `OPEN`                | `INT-07` and `INT-12` are identified; coordinator and ENERGY/GRID owners must review before interface conclusions are accepted                                                         |

**Step 6 gate: CONDITIONALLY COMPLETE — confirmed by responsible GRID
researcher Giulia Giacomini on 2026-12-23.**

The required verification register, targeted diagnostics, issue
classification, and deferred testing plan are complete for the examined GRID
implementation. The gate is conditional because `GRID-F02`/`GRID-F06` require
coordinated ENERGY-GRID boundary and scenario-identity evidence, and
`GRID-F07` prevents generic acceptance of current limit helpers. These open
items do not prevent classification of the confirmed local implementation
defects, but they block dependent interface conclusions and interventions.

This confirmation records technical completion of GRID Step 6 only. It does
not authorize debugging, decluttering, testing changes, or simulator source
modification. The open items remain assigned to the ENERGY/GRID owners and
audit coordinator for the applicable centralized review and later intervention
phases.

## 6. Step 7 checklist and exit gate

| Check                                                                               | Status                       | Evidence / limitation                                                                                                                                                                                           |
| ----------------------------------------------------------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Stable IDs assigned to significant findings                                         | `PASS`                     | `GRID-F01`–`GRID-F07` are stable identifiers and are referenced by the verification register and deferred tests                                                                                            |
| Affected section, files, functions, models, and interfaces identified               | `PASS`                     | Each finding identifies its GRID scope; `GRID-F02` and `GRID-F06` explicitly link ENERGY-GRID interfaces `INT-07`/`INT-12`                                                                              |
| Expected and observed behavior recorded from independent requirements or invariants | `PASS`                     | Requirements are separated from observations; Step 6 diagnostics provide independent expected values for the runtime findings                                                                                   |
| Decisive evidence verified against the analyzed revision                            | `PASS`                     | Source locations, workbook evidence, runtime commands, and current revision `5720e3b551add7195116ed74a296ea5acfcf7009` are recorded                                                                           |
| Plausible alternative explanations investigated before confirmation                 | `PASS` with `OPEN` items | Pandapower timestep capability was tested and rejected as an explanation for `GRID-F01`; producer-side sign transformation and generic-limit applicability remain explicitly unresolved rather than confirmed |
| Finding types distinguished                                                         | `PASS`                     | Confirmed defects, integration discrepancy, known limitation, and suspected/open interface anomaly are labelled separately                                                                                      |
| Severity, confidence, dependencies, and downstream impact recorded                  | `PASS`                     | The issue register records classification, severity, confidence, impact, ownership, and required later verification                                                                                             |
| Cross-section findings flagged for coordinator review                               | `OPEN`                     | `INT-07` and `INT-12` require ENERGY/GRID owner and coordinator review; this is not silently resolved by GRID evidence                                                                                      |
| Duplicate findings merged and no intervention authorized                            | `PASS`                     | The register consolidates the Step 6 findings; intervention design is intentionally deferred to Step 8 and later phases                                                                                         |

**Step 7 gate: CONDITIONALLY COMPLETE — confirmed by responsible GRID
researcher Giulia Giacomini on 2026-12-23.**

The GRID findings are consolidated, classified, severity-ranked, and linked to
their decisive evidence and downstream dependencies. Confirmed defects are
separated from the open ENERGY-GRID boundary and generic-limit questions.
`INT-07`/`INT-12` remain cross-section items for coordinator review, so the
gate is conditional for interface conclusions and any dependent intervention.

This confirmation records technical completion of GRID Step 7 only.
Completing Step 7 does not authorize source changes or interventions.

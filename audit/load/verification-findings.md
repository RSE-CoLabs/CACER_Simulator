# LOAD Verification and Findings Register

| Field | Value |
|---|---|
| Section / scope | `LOAD` - retained v1 appliance emulation, provider assembly, and supported scenario alternatives |
| Audit step(s) | Steps 6–7: Implementation and Functional Verification; Issue Identification and Classification |
| Owner / reviewer | Giulia Giacomini; Step 6 and Step 7 gates confirmed on 2026-12-22 |
| Source baseline | Git commit `e5d1d54c8b299d699cb080eb34cb5d4ce970f8cd`; simulator source unchanged during Steps 6–7 |
| Environment | Windows; `.venv\Scripts\python.exe` Python 3.11.9; repository `config.yml`; preserved generated 15-minute outputs |
| Artifact status | Reviewed; Step 6 confirmed `CONDITIONALLY COMPLETE` and Step 7 confirmed `COMPLETE` by Giulia Giacomini on 2026-12-22 |
| Last updated | 2026-12-22 |

This register records targeted implementation diagnostics only. No simulator
source code was changed. The accepted equations, requirements, and model
assumptions are owned by [scientific-models.md](scientific-models.md); execution
and data-flow ownership remains in [functional-map.md](functional-map.md).

## 1. Verification method and run evidence

Both diagnostics below were reproduced on 2026-12-22 from the repository root
at Git revision `e5d1d54c8b299d699cb080eb34cb5d4ce970f8cd` with
`.venv\Scripts\python.exe` (Python 3.11.9), the repository `config.yml`, and the
preserved generated outputs. Neither diagnostic uses random sampling, so a
random seed is not applicable. They did not modify simulator source or
configuration.

### Diagnostic A - appliance placement, third use, and 15-minute alignment

Exact command:

```powershell
@'
import math
import random
import tempfile
from pathlib import Path
import pandas as pd
import yaml

from src import Functions_Load_Emulator_and_DSM as load
from src.Functions_General import generate_calendar_modified

results = []
config = yaml.safe_load(open('config.yml'))
profiles = pd.read_excel(config['filename_appliances_load'], index_col=0, sheet_name='load_profile')
profile = profiles['washing_machine']

# T01: independent appliance energy conservation for a complete activation.
for start in (0, 10, 95):
    user = pd.DataFrame(0.0, index=range(96), columns=[0, 1])
    spill = pd.DataFrame(0.0, index=range(96), columns=[0])
    user, spill = load.add_appliance(profile, start, 0, user, spill)
    observed = float(user[0].sum() + spill.iloc[:, 0].sum())
    expected = float(profile.sum())
    results.append(('T01', start, observed, expected, math.isclose(observed, expected, rel_tol=0, abs_tol=1e-12)))

# T02: deterministic third-use argument trace.
original = load.add_appliance
calls = []
def recorder(appliance_profile, start_time, day, user_consumption_df, df_2):
    calls.append((float(start_time), day))
    return user_consumption_df, df_2
load.add_appliance = recorder
try:
    cols = ['washing_machine']
    first = pd.DataFrame({'washing_machine': [10.0]})
    second = pd.DataFrame({'washing_machine': [30.0]})
    third = pd.DataFrame({'washing_machine': [60.0]})
    load.create_single_user_load_profile(first, second, third, 1, cols)
finally:
    load.add_appliance = original
results.append(('T02', calls, calls == [(10.0, 0), (30.0, 0), (30.0, 0)], calls == [(10.0, 0), (30.0, 0), (60.0, 0)]))

# T03: persisted 15-minute output completeness and monotonic alignment.
for name in ('files/energy/input/emulated_load_profile.csv', 'files/energy/carichi.csv'):
    df = pd.read_csv(name, parse_dates=['datetime'])
    delta = df['datetime'].diff().dropna().dt.total_seconds().unique().tolist()
    results.append(('T03', name, len(df), df['datetime'].iloc[0], df['datetime'].iloc[-1], delta, int(df.isna().sum().sum()), bool(df['datetime'].is_monotonic_increasing)))

# T04: the emulator calendar helper is fixed at 15-minute resolution.
cal = generate_calendar_modified(pd.Timestamp('2026-01-01').to_pydatetime(), pd.Timestamp('2026-01-01').to_pydatetime())
results.append(('T04', len(cal), str(cal['datetime'].iloc[0]), str(cal['datetime'].iloc[-1]), cal['datetime'].diff().dropna().dt.total_seconds().unique().tolist()))

for row in results:
    print(row)
'@ | .\.venv\Scripts\python.exe -
```

Observed output:

```text
Generate calendar:

**** Calendar successfully created! *****
('T01', 0, 0.623, 0.623, True)
('T01', 10, 0.623, 0.623, True)
('T01', 95, 0.623, 0.623, True)
('T02', [(10.0, 0), (30.0, 0), (30.0, 0)], True, False)
('T03', 'files/energy/input/emulated_load_profile.csv', 35040, Timestamp('2026-01-01 00:00:00'), Timestamp('2026-12-31 23:45:00'), [900.0], 0, True)
('T03', 'files/energy/carichi.csv', 35040, Timestamp('2026-01-01 00:00:00'), Timestamp('2026-12-31 23:45:00'), [900.0], 0, True)
('T04', 96, '2026-01-01 00:00:00', '2026-01-01 23:45:00', [900.0])
```

### Diagnostic B - LOAD-to-ENERGY interface identity

Exact command:

```powershell
@'
from pathlib import Path
import pandas as pd
import yaml

config = yaml.safe_load(open('config.yml'))
load = pd.read_csv(config['filename_carichi'], index_col='datetime', parse_dates=True)
registry = yaml.safe_load(open(config['filename_registry_user_types_yml']))
print('LOAD rows/columns:', len(load), list(load.columns))
print('LOAD index:', load.index[0], load.index[-1], load.index.to_series().diff().dropna().dt.total_seconds().unique().tolist())
print('LOAD NaNs:', int(load.isna().sum().sum()), 'negative cells:', int((load.select_dtypes('number') < 0).sum().sum()), 'zero cells:', int((load.select_dtypes('number') == 0).sum().sum()))
for user, settings in registry.items():
    if not settings.get('consuming') or user not in load.columns:
        continue
    energy_path = Path(config['foldername_result_energy']) / (user + '.csv')
    if not energy_path.exists():
        print('USER', user, 'energy output missing')
        continue
    energy = pd.read_csv(energy_path, index_col='datetime', parse_dates=True)
    same_index = load.index.equals(energy.index)
    source_col = load[user]
    if settings.get('type') == 'consumer':
        compared = energy['Eprel'].astype(float)
        field = 'Eprel'
    elif settings.get('type') == 'prosumer':
        compared = energy['Eut'].astype(float)
        field = 'Eut'
    else:
        print('USER', user, 'type', settings.get('type'), 'not checked')
        continue
    diff = (compared.to_numpy() - source_col.to_numpy())
    print('USER', user, settings.get('type'), 'rows', len(energy), 'same_index', same_index, 'field', field, 'max_abs_diff', float(abs(diff).max()), 'NaNs', int(energy.isna().sum().sum()))
'@ | .\.venv\Scripts\python.exe -
```

Observed output:

```text
LOAD rows/columns: 35040 ['household_small_1', 'household_small_prosumer']
LOAD index: 2026-01-01 00:00:00 2026-12-31 23:45:00 [900.0]
LOAD NaNs: 0 negative cells: 0 zero cells: 0
USER household_small_1 consumer rows 35040 same_index True field Eprel max_abs_diff 0.0 NaNs 210240
USER household_small_prosumer prosumer rows 35040 same_index True field Eut max_abs_diff 4.999810170880359e-05 NaNs 0
```

The consumer ENERGY output contains six intentionally empty, non-applicable
columns, accounting for its 210,240 total NaNs. The compared `Eprel` field is
complete and exactly equal to the LOAD input.

### Verification register

| ID | Calculation / path | Independent expected behavior and conditions | Tolerance | Observed result | Evidence / status |
|---|---|---|---|---|---|
| `LOAD-T01` | `add_appliance()` profile placement and midnight spillover, `src/Functions_Load_Emulator_and_DSM.py:268-304` | For one appliance cycle with starts 0, 10, and 95, the current-day contribution plus returned spillover must equal the source profile energy. This checks timestep-energy conservation independently of sampled scheduling. | Absolute difference `<= 1e-12` workbook units | Expected profile sum `0.623`; observed sums `0.623`, `0.623`, and `0.623`; all three passed. | `TEST`, command above; `PASS` |
| `LOAD-T02` | Third-use branch in `create_single_user_load_profile()`, `src/Functions_Load_Emulator_and_DSM.py:307-355` | With distinct starts 10, 30, and 60, `add_appliance()` must receive 10, 30, and 60 exactly once. | Exact argument equality | Observed calls were `(10, 0)`, `(30, 0)`, `(30, 0)`. The third call uses `start_time_2`, not `start_time_3`. | `TEST` plus `CODE`; `ISSUE`, confirmed as `LOAD-F04` |
| `LOAD-T03` | Persisted ordinary profile and assembled `carichi.csv` temporal alignment | Approved 2026 one-year 15-minute output must contain 35,040 rows, run from `2026-01-01 00:00:00` through `2026-12-31 23:45:00`, have 900-second spacing, monotonic timestamps, and no NaNs. | Exact row/timestamp conditions; NaN count `0` | Both `files/energy/input/emulated_load_profile.csv` and `files/energy/carichi.csv` passed all conditions. | `TEST` / `RUNTIME`; `PASS` for the preserved 15-minute outputs |
| `LOAD-T04` | `generate_calendar_modified()`, `src/Functions_General.py:266-299` | A one-day retained-v1 calendar must expose 96 quarter-hour timestamps for the fixed 15-minute appliance model. | Exact count and 900-second spacing | Observed 96 rows from `00:00` through `23:45`, spacing 900 seconds. | `TEST` / `CODE`; `PASS` for the 15-minute path, but this confirms the helper is not an hourly implementation |
| `LOAD-T05` | `run_load_emulator_v1()` and wrapper branch selection, `src/Functions_Load_Emulator_and_DSM.py:961-1024`, `src/Functions_Energy_Model.py:1958-1967` | Default wrapper must select retained v1 ordinary emulation and preserve supported replay/reduced-appliance alternatives; DSM is outside the minimum baseline but remains a separate legacy path. | Branch and output-schema inspection; runtime evidence required for each scenario | Static code selects v1 with defaults `(False, False, True, True, True)`. Existing Step 2 runtime evidence records ARERA, real-profile, and workbook-provider 15-minute paths reaching `carichi.csv`; this Step 6 diagnostic did not rerun the full notebook. | `CODE` / prior `RUNTIME`; `PASS` for examined branch selection, full regression deferred |
| `LOAD-T06` | Provider assembly and missing-data handling, `src/Functions_General.py:677-790,795-895` | Zero must remain valid. A NaN or absent expected timestamp must fail before downstream consumption with an actionable message directing external completion/preprocessing; no silent zero fill or drop is allowed. | Exact error condition and message requirement | Existing assembly has a generic NaN assertion (`ERROR: Indexing failure! NaN found in ...`) after concatenation, but no explicit completeness check, no provider-specific missing-timestamp check, and no required preprocessing guidance. The committed configuration also lacks `filename_load` for the real-profile branch. | `CODE` / prior `RUNTIME`; `ISSUE` against `LOAD-REQ-12`, carried by `LOAD-B05` and `LOAD-F02`; zero-value acceptance and malformed-input runtime cases remain unexecuted |
| `LOAD-T07` | Hourly mode and aggregation, `src/Functions_General.py:126-167,266-299`; `src/Functions_Load_Emulator_and_DSM.py:78-210,307-355` | For `delta_t: "1H"`, an annual output must contain 8,760 ordered hourly kWh values, and each complete hour must equal the sum of its four quarter-hourly kWh/15min values. | Exact row count; justified floating-point tolerance for sums | The appliance calendar helper is hard-coded to `15Min`; prior Step 2 evidence confirms the shared hourly run fails upstream in `generate_calendar()` before LOAD execution. No hourly LOAD result exists to verify. | `CODE` / prior `RUNTIME`; `ISSUE` / blocking for hourly verification, carried by `LOAD-F01`, `LOAD-B02`, and `LOAD-B04` |
| `LOAD-T08` | Stochastic reproducibility, `src/Functions_Load_Emulator_and_DSM.py:78-210`; provider random factor, `src/Functions_General.py:724-737` | Under the approved seeded-regression requirement, repeated runs with the same seed, inputs, and scenario must produce identical output values and timestamps; all LOAD randomness must use the documented seed policy. | Exact equality for deterministic replay | Python `random` and NumPy random calls are present, but no seed is configured by the wrapper or provider assembly. Deterministic baseline equality was therefore not available from the current entry point. | `CODE` / `INFERENCE` grounded in implementation; `ISSUE` against `LOAD-REQ-02`, carried by `LOAD-B01`; seeded runtime comparison deferred |
| `LOAD-T14` | LOAD CSV to ENERGY input alignment, `src/Functions_Energy_Model.py:301-305` | `filename_carichi` must provide the ENERGY consumer with the same ordered datetime index and one load column per consuming user. The preserved 15-minute case must have 35,040 rows and 900-second spacing. | Exact index equality, row count, and spacing | `files/energy/carichi.csv` has columns `household_small_1` and `household_small_prosumer`, 35,040 rows, identical first/last timestamps, and 900-second spacing. No NaNs or negative numeric LOAD values were observed. | `TEST` / `RUNTIME`; `PASS` for the preserved 15-minute interface |
| `LOAD-T15` | Consumer LOAD identity in ENERGY, `src/Functions_Energy_Model.py:354-356` | For a consumer, `Eprel` and `Eut` must equal the corresponding LOAD column without timestep rescaling or sign inversion. | Exact equality on the in-memory/read-back numeric values | `household_small_1.csv` has the same 35,040 timestamps and `max_abs(Eprel - carichi[household_small_1]) = 0.0`. Other output fields are intentionally empty for a consumer and are not treated as LOAD-interface failures. | `TEST` / `CODE`; `PASS` |
| `LOAD-T16` | Prosumer LOAD identity in ENERGY, `src/Functions_Energy_Model.py:405-408` | For a prosumer, `Eut` must equal the corresponding LOAD column; persisted energy output formatting may introduce only the documented four-decimal rounding error. | `<= 0.00005` kWh per timestep, matching `%.4f` serialization at `src/Functions_Energy_Model.py:230` | `household_small_prosumer.csv` has the same index and `max_abs(Eut - carichi[household_small_prosumer]) = 0.0000499981` kWh. No sign inversion or timestep factor was observed. | `TEST` / `CODE`; `PASS` with serialization tolerance |

## 2. Issue register

### Consolidated classification

| ID | Classification | Category | Severity | Confidence | Scope / ownership | Status and dependency |
|---|---|---|---|---|---|---|
| `LOAD-F01` | Confirmed defect | Functional / integration | High for hourly mode; none for approved 15-minute baseline | High | Shared GEN calendar producer; LOAD/ENERGY verification | Open until `LOAD-B02` and `LOAD-B04` are implemented and `LOAD-T12` passes |
| `LOAD-F02` | Confirmed defect | Configuration / integration | Medium | High | LOAD/GEN real-profile configuration | Open until `LOAD-B03` and provider validation pass |
| `LOAD-F03` | Verified behavior, not a defect | Functional / integration evidence | N/A | High | LOAD providers through ENERGY/FIN/reporting | Closed as execution evidence; retain as regression requirement |
| `LOAD-F04` | Confirmed defect | Functional / scientific implementation | Medium | High | `LOAD-M01`, third-use placement | Open until `LOAD-B06` and `LOAD-T09` pass |
| `LOAD-F05` | Confirmed defect | Functional / reproducibility | Medium | High | LOAD stochastic entry points | Open until `LOAD-B01` and `LOAD-T10` pass |
| `LOAD-F06` | Confirmed defect | Data validation / functional | High | High for policy non-compliance; medium for provider-specific runtime effects | All `LOAD-M02` providers | Open until `LOAD-B05` and `LOAD-T11` pass |
| `LOAD-F07` | Merged duplicate alias | Functional / integration | See `LOAD-F01` | High | Same hourly blocker as `LOAD-F01` | Do not count separately; all references resolve to `LOAD-F01` |
| `LOAD-F08` | Confirmed discrepancy | Scientific implementation / functional | Medium | High | Flexible-appliance activation in `LOAD-M01` | Open under `LOAD-B07`; accepted broader simplifications remain unaffected |
| `LOAD-F09` | Missing information | Data provenance / documentation | Low for current baseline; potentially consequential for final audit provenance | High that evidence is missing | Responsible researcher; provider and v1 input documentation | Non-blocking for Step 7; due under `LOAD-REQ-18`/`LOAD-REQ-20` |
| `LOAD-F10` | Known limitation | Scientific applicability / boundary | Low for annual baseline; unknown for short windows | High | `LOAD-M01` simulation-window boundary | Accepted under `LOAD-REQ-24`; reopen only if short-window support is required |

### `LOAD-F01` - Hourly execution is blocked by shared calendar construction

| Field | Content |
|---|---|
| Status / classification | Confirmed defect; functional / integration |
| Location / scope | `src/Functions_General.py`, `generate_calendar()`; `INT-01`/`INT-02`; requested `delta_t: "1H"` scenario |
| Expected / observed | `LOAD-REQ-03` requires the hourly baseline to reach LOAD and produce 8,760 ordered hourly values. `LOAD-RUN-01` stopped before LOAD with `ValueError: Length of values (1152) does not match length of index (1224)` because day counts and tariff vectors use the fixed quarter-hour value 96. |
| Decisive evidence / alternative checked | `RUNTIME` `LOAD-RUN-01` and `CODE` at `src/Functions_General.py:191-230`. The run changed only `delta_t`, used the approved environment, and restored configuration and outputs afterward; the unrelated ZMQ warning did not stop execution. |
| Impact | Hourly LOAD, ENERGY, reporting, and hourly LOAD-to-ENERGY verification cannot execute. The approved 15-minute baseline remains valid. Severity: high for hourly mode. |
| Next action | `LOAD-B02` and `LOAD-B04`; rerun the hourly baseline and `LOAD-T12`. Joint GEN/LOAD/ENERGY ownership is required. |

### `LOAD-F02` - Real-profile provider is absent from committed configuration

| Field | Content |
|---|---|
| Status / classification | Confirmed defect; configuration / integration |
| Location / scope | `src/Functions_General.py:847`, `config.yml`, real-profile provider |
| Expected / observed | A supported real-profile scenario must be selectable reproducibly from committed configuration. The implementation reads `config["filename_load"]`, but that key is absent; `LOAD-RUN-03` succeeded only after temporary injection of the key. |
| Decisive evidence / alternative checked | `CODE` and `RUNTIME` `LOAD-RUN-03`. The provider implementation itself completed with a valid fixture, excluding a general inability to execute the branch. |
| Impact | Real-profile execution is structurally possible but not reproducibly configured. Severity: medium; it does not affect ARERA, workbook, or emulated baseline paths. |
| Next action | `LOAD-B03`; define and validate the real-profile input contract, then retain the scenario in `LOAD-T13`. |

### `LOAD-F03` - Required 15-minute provider paths execute successfully

| Field | Content |
|---|---|
| Status / classification | Verified behavior; not a defect |
| Location / scope | ARERA, real-profile, and workbook branches in `load_profile_single_user()` through ENERGY/FIN/reporting |
| Expected / observed | Each required provider path should produce a complete 35,040-row `carichi.csv` and complete the main notebook. `LOAD-RUN-02`–`LOAD-RUN-04` did so without cell errors. |
| Evidence / limitation | `RUNTIME` records in the functional map. This proves execution and structural integration, not source provenance or scientific representativeness. |
| Impact | These paths must be preserved as regression scenarios. No corrective action is required for this finding. |
| Next action | Retain in `LOAD-T13`; provenance remains separately tracked by `LOAD-F09`. |

### `LOAD-F04` - Third activation uses the second start time

| Field | Content |
|---|---|
| Status / classification | Confirmed defect; functional / scientific implementation |
| Location / scope | `src/Functions_Load_Emulator_and_DSM.py`, `create_single_user_load_profile()`, third-use branch; `LOAD-M01` |
| Expected | When `start_time_3` is present, the third appliance cycle is placed at `start_time_3`, with its own spillover state. This is `LOAD-REQ-13` and the reconstructed `LOAD-M01` equation. |
| Observed | The branch tests `start_time_3` but calls `add_appliance(..., start_time_2, ...)`. The isolated deterministic trace recorded starts 10, 30, 30 instead of 10, 30, 60. |
| Decisive evidence / alternative checked | `CODE` at `src/Functions_Load_Emulator_and_DSM.py:348-354`; `TEST` `LOAD-T02`. The alternative explanation that the third input was not populated was excluded by the fixture containing finite, distinct values. |
| Impact | Third-use temporal shape and energy placement can be wrong; total-energy-only checks may miss it. Severity: medium for multi-use scenarios; annual baseline impact depends on sampled third uses. |
| Next action | `LOAD-B06`: correct and verify the argument during Debugging; use a temporal-profile assertion with distinct starts and spillover. No correction is authorized by this audit. |

### `LOAD-F05` - Required deterministic seed policy is not implemented

| Status / classification | Confirmed functional / reproducibility issue |
|---|---|
| Location / scope | `create_appliance_start_time()`, provider random variation, default wrapper; `LOAD-M01`/`LOAD-M02` |
| Expected / observed | `LOAD-REQ-02` requires seeded baseline and regression evidence. The implementation uses Python `random.choices()` and NumPy random generation without setting or accepting a seed at the approved wrapper boundary. |
| Evidence / alternative checked | `CODE` at `src/Functions_Load_Emulator_and_DSM.py:78-210` and `src/Functions_General.py:724-737`; existing baseline record notes no explicit seed. This is not explained by `flag_last_dict`, which is a separate replay scenario preserved under `LOAD-REQ-08`. |
| Impact | Numeric regression cannot distinguish intended stochastic variation from an implementation change. Severity: medium; affects later regression acceptance, not the accepted scientific distributions. |
| Next action | `LOAD-B01`: define and implement a seed policy without changing distributions, then compare repeated seeded runs. |

### `LOAD-F06` - Missing-data handling does not meet the approved actionable policy

| Status / classification | Confirmed functional/data-validation issue; zero handling itself was not contradicted |
|---|---|
| Location / scope | Provider assembly in `load_profile_single_user()` and `load_profile_all_users()`; all `LOAD-M02` providers |
| Expected / observed | `LOAD-REQ-12` requires NaNs and absent expected timestamps to fail clearly before consumption and instruct the user to complete/preprocess data externally. The implementation relies on a late generic NaN assertion and row concatenation; it does not explicitly validate timestamp completeness or provide the required guidance. A committed `filename_load` entry is also absent for reproducible real-profile selection (`LOAD-F02`). |
| Evidence / alternative checked | `CODE` at `src/Functions_General.py:677-790,795-895`; preserved complete outputs contain no NaNs (`LOAD-T03`). Complete-output success does not establish malformed-input behavior, so the missing-data conclusion is not based on interpreting zero as missing. |
| Impact | Incomplete provider data can fail late or with an insufficient diagnostic, and a real-profile scenario cannot be selected from committed configuration alone. Severity: high for input integrity; provider-specific malformed fixtures are still needed to characterize exact failure modes. |
| Next action | `LOAD-B05` and `LOAD-B03`: add pre-assembly completeness/configuration validation during Debugging and test zero, NaN, missing timestamp, and valid real-profile cases. |

### `LOAD-F07` - Hourly verification is blocked before LOAD execution

| Status / classification | Merged duplicate alias of `LOAD-F01`; retained for stable cross-references |
|---|---|
| Resolution | Step 7 determined that this record describes the same trigger, affected path, evidence, and correction dependencies as published finding `LOAD-F01`. It is not counted as a separate defect. |
| Cross-reference | Interpret every `LOAD-F07` reference as `LOAD-F01`; keep `LOAD-T07` as the Step 6 verification record and `LOAD-T12` as the deferred post-correction test. |

### `LOAD-F08` - Flexible-appliance activation does not implement the accepted weekday rule

| Field | Content |
|---|---|
| Status / classification | Confirmed discrepancy; scientific implementation / functional |
| Location / scope | `create_appliance_start_time()` and default `run_load_emulator()` flags; washing machine and dishwasher activation |
| Expected / observed | `LOAD-REQ-22` requires the existing weekday-category activation probabilities for both flexible appliances. The default wrapper bypasses activation probabilities, and the probabilistic branch applies them only to washing machines despite a dishwasher row in the input sheet. |
| Decisive evidence / alternative checked | `CODE` at `src/Functions_Load_Emulator_and_DSM.py:78-210`; `REQUIREMENT LOAD-REQ-22`. This is not the accepted independent-sampling simplification under `LOAD-REQ-23`: the discrepancy concerns whether a daily cycle exists, not correlation between cycles. |
| Impact | Flexible appliances are forced to activate at least once per day in the default scenario and dishwasher weekday activation is ignored. Severity: medium for behavioral profile shape. |
| Next action | `LOAD-B07`; verify deterministic activation draws while preserving the accepted one-to-three-use distribution and other simplifications. |

### `LOAD-F09` - Detailed LOAD input provenance remains incomplete

| Field | Content |
|---|---|
| Status / classification | Missing information; data provenance / documentation |
| Location / scope | V1 workbooks and provider source documentation; `LOAD-Q05`, `LOAD-IN-01`–`LOAD-IN-07` |
| Expected / observed | Provider documentation is reported to exist, but the exact research-centre paper and quantity-to-source mapping are not yet available in the repository. Some, but not all, v1 inputs derive from that unidentified paper. |
| Evidence / alternative checked | `REQUIREMENT LOAD-REQ-14`, `LOAD-REQ-18`, and `LOAD-REQ-20`; repository inspection found no authoritative complete mapping. No undocumented source attribution was inferred. |
| Impact | Historical provenance cannot yet be independently audited. Units, calibration, and current scientific suitability remain accepted under `LOAD-REQ-16`/`LOAD-REQ-17`, so this is non-blocking for Step 7. |
| Next action | Responsible researcher supplies provider documentation by the end of debugging and completes detailed mapping before overall audit closure. |

### `LOAD-F10` - Simulation-window boundary is validated only for annual runs

| Field | Content |
|---|---|
| Status / classification | Known limitation; scientific applicability / boundary |
| Location / scope | `add_appliance()` and annual `LOAD-M01` aggregation |
| Expected / observed | Internal midnight spillover is conserved (`LOAD-T01`), but no pre-window carry-in or final carry-out is represented. `LOAD-REQ-24` accepts this approximation for the annual baseline; short-window simulations are not validated. |
| Evidence / alternative checked | `CODE`, `TEST LOAD-T01`, and `REQUIREMENT LOAD-REQ-24`. Energy conservation across an internal boundary does not establish conservation at the external simulation boundaries. |
| Impact | Negligible by accepted requirement for the annual reference case; unknown for short simulations. |
| Next action | Preserve and document the annual-only applicability limit. Reopen only if short-window support becomes an approved requirement. |

## 3. Checklist status

| Step 6 check | Status | Evidence and limitation |
|---|---|---|
| Compare code operations with reconstructed equations, units, signs, indices, timestep factors, aggregation, and constraints | `ISSUE` | `LOAD-T01` passes appliance placement conservation; `LOAD-T02` confirms third-use placement defect; hourly aggregation cannot yet be exercised (`LOAD-T07`). |
| Examine input parsing, preprocessing, missing values, output meaning, and temporal alignment | `ISSUE` | `LOAD-T03` passes preserved 15-minute output shape/alignment and no-NaN result; `LOAD-T06` confirms missing-data validation is not compliant and real-profile configuration is incomplete. |
| Examine principal paths and required alternative modes for failures, silent errors, shared-state effects, and stochastic reproducibility | `ISSUE` | Default v1 branch and prior provider runtime paths are traceable; seed policy is absent (`LOAD-F05`), and DSM remains outside the minimum baseline. Replay and reduced-appliance alternatives are preserved, not removed. |
| Flag discrepancies at upstream/downstream boundaries for centralized review | `PASS` for the preserved 15-minute exchange; `OPEN` for hourly semantics | `LOAD-T14`–`LOAD-T16` confirm the 15-minute schema, index, direct energy handoff, and sign/scaling behavior for consumer and prosumer paths. Hourly interpretation remains unverified because `LOAD-F01` blocks hourly execution and requires later joint review. |
| Specify independent expected results, verification method, and tolerance for each critical calculation | `PASS` | `LOAD-T01`–`LOAD-T16` define independent expectations, conditions, and tolerances or exact criteria. |
| Run targeted diagnostics needed to confirm/reject suspected defects | `PASS` | The isolated `.venv` diagnostic executed `LOAD-T01`–`LOAD-T04`; prior runtime evidence is explicitly reused for provider/hourly conclusions. No full regression suite was claimed. |
| Record expected versus observed results, tolerances, triggering conditions, and alternatives | `PASS` | Verification and issue tables above record these separately. |
| Define later systematic, boundary, integration, regression, and stochastic tests | `PASS` | Deferred test plan below; no systematic test suite was implemented during the audit. |

## 4. Deferred Testing Plan

| ID | Behavior | Independent acceptance criterion | Method / dependency | Linked finding |
|---|---|---|---|---|
| `LOAD-T09` | Third-use temporal placement | Distinct starts 10/30/60 produce one cycle at each start, including correct next-day spillover; no duplicate second-use placement | Isolated fixture after `LOAD-B06`; compare time-indexed vectors, not only total energy | `LOAD-F04` |
| `LOAD-T10` | Seeded stochastic reproducibility | Two complete seeded v1 runs have identical timestamps and values; changing the seed changes only stochastic schedule/variation as intended | Full retained-v1 and provider scenarios after `LOAD-B01`; preserve seed and inputs | `LOAD-F05` |
| `LOAD-T11` | Missing-data policy | Complete zero-valued input passes; NaN and each absent expected timestamp fail before consumption with actionable external-preprocessing guidance | Provider fixtures for emulated, real, ARERA, and workbook paths after `LOAD-B05` | `LOAD-F06` |
| `LOAD-T12` | Hourly aggregation | For every complete hour, `E_h = sum(E_h,j^15min)` within documented floating-point tolerance; annual output has 8,760 rows and no duplicate/missing timestamps | Requires shared hourly calendar correction and LOAD/ENERGY joint review under `LOAD-B02`/`LOAD-B04` | `LOAD-F01` (`LOAD-F07` merged alias) |
| `LOAD-T13` | Provider integration regression | ARERA, real-profile, workbook, emulated, replay, and reduced-appliance scenarios produce expected schemas, complete aligned indices, valid zero values, and no silent data repair | Full scenario runner after configuration and validation corrections; retain isolated outputs and logs | `LOAD-F01`, `LOAD-F02`, `LOAD-F06` |

## 5. Step 6 handoff and exit-gate assessment

Completed: critical local appliance placement, spillover conservation, preserved
15-minute output alignment, default branch selection, known defect paths, and
the LOAD-to-ENERGY 15-minute interface were examined. `LOAD-T01`, `LOAD-T03`,
and `LOAD-T14`–`LOAD-T16` support the accepted 15-minute timestep-energy
construction and direct ENERGY handoff, while `LOAD-T02`, `LOAD-T06`,
`LOAD-T07`, and `LOAD-T08` provide decisive evidence for implementation
findings.

Open or blocking items:

1. `LOAD-F01` blocks hourly LOAD verification until the shared GEN calendar
   path is corrected and jointly reassessed.
2. Exact malformed-input failure behavior still needs fixture-backed tests,
   although the current implementation is already non-compliant with the
   approved actionable-message requirement.
3. Seeded full-run equality remains unexecuted because no seed policy exists.
4. Hourly LOAD-to-ENERGY semantics remain open as part of the `LOAD-F01`
   blocker; the preserved 15-minute contract is not extrapolated to hourly
   mode.

**Confirmed Step 6 gate: CONDITIONALLY COMPLETE.** The required implementation
and functional checks were performed to the extent reachable at the current
revision, and confirmed defects and limitations are linked to actionable later
tests and intervention candidates. The gate is conditional because hourly
execution remains unresolved, while missing-data and seeded regression
behavior require later verification. Giulia Giacomini reviewed and confirmed
this gate status on 2026-12-22 and indicated readiness to proceed to Step 7.
This confirms completion of Step 6 only; it does not approve any debugging
intervention.

No Step 8 intervention plan is created by this step. The existing candidates
`LOAD-B01`, `LOAD-B02`, `LOAD-B03`, `LOAD-B04`, `LOAD-B05`, and `LOAD-B06` are
referenced rather than approved for implementation.

## 6. Step 7 unresolved questions and cross-section handoff

| Item | Status and missing evidence | Impact / owner |
|---|---|---|
| Hourly LOAD-to-ENERGY contract (`INT-01`/`INT-02`) | `OPEN`: the accepted four-quarter-hour summation rule cannot be executed until `LOAD-F01` is corrected. | Blocks the hourly interface conclusion and `LOAD-T12`; shared GEN/LOAD/ENERGY ownership and coordinator review. |
| Provider-specific malformed inputs | `OPEN` runtime characterization: policy non-compliance is confirmed by `LOAD-F06`, but isolated NaN and missing-timestamp fixtures have not yet established every provider's exact failure point. | Does not change defect status; affects debugging design and `LOAD-T11`. LOAD/GEN owner. |
| Detailed source provenance | `LOAD-F09`, missing exact citation and input-to-source mapping. | Non-blocking for Step 7; responsible researcher, due before overall audit closure. |
| Short-window boundary behavior | `LOAD-F10`, deliberately unvalidated outside the annual baseline. | Accepted limitation; no owner action unless scope changes. |

The consequential cross-section item is `LOAD-F01`: the GEN calendar producer
prevents LOAD and ENERGY from exercising the approved hourly contract. The
15-minute LOAD-to-ENERGY exchange is verified by `LOAD-T14`–`LOAD-T16` and does
not require escalation as a discrepancy. `LOAD-F02` and `LOAD-F06` concern the
LOAD/GEN provider and validation boundary. No GRID-side conclusion is made in
this section.

## 7. Step 7 checklist status

| Step 7 check | Status | Evidence / limitation |
|---|---|---|
| Assign stable IDs and identify affected section, file, function, model, and interfaces | `PASS` | `LOAD-F01`–`LOAD-F10`; published IDs are preserved, and duplicate `LOAD-F07` is retained as an alias rather than renumbered. |
| Record expected behavior, independent source, observed behavior, trigger, impact, and decisive evidence | `PASS` | Detailed records link `REQUIREMENT`, `CODE`, `RUNTIME`, and `TEST` evidence and state triggering scenarios. |
| Verify decisive references and test plausible alternative explanations | `PASS` | Runtime/configuration alternatives are recorded for `LOAD-F01`–`LOAD-F06`; `LOAD-F08` distinguishes the activation discrepancy from accepted behavioral simplifications; `LOAD-F09` avoids inferred provenance. |
| Distinguish confirmed defects, suspected anomalies, limitations, and missing information | `PASS` | Six confirmed defects/discrepancies (`F01`, `F02`, `F04`–`F06`, `F08`), one verified non-defect (`F03`), one missing-information finding (`F09`), and one known limitation (`F10`) are separated. `F07` is a merged alias. |
| Classify issue category, severity, confidence, dependencies, gaps, and downstream effects | `PASS` | Consolidated classification table and detailed records above. |
| Merge duplicates and flag cross-section findings | `PASS` | `LOAD-F07` is merged into `LOAD-F01`; GEN/LOAD/ENERGY hourly ownership and LOAD/GEN provider-validation ownership are explicit. |

## 8. Step 7 exit-gate assessment

**Confirmed Step 7 gate: COMPLETE.** Significant LOAD findings are traceable,
classified, severity-rated, linked to decisive evidence, and separated from
verified behavior, accepted limitations, and missing information. No suspected
anomaly is presented as a confirmed defect. The duplicate hourly record is
merged without invalidating prior references, and consequential cross-section
ownership is explicit.

The remaining `OPEN` evidence affects later correction design, hourly
interface verification, and final provenance closure; it does not prevent
accurate Step 7 classification. Giulia Giacomini reviewed and confirmed this
gate on 2026-12-22. Completion of Step 7 does not authorize debugging,
decluttering, or automatic progression to Step 8.

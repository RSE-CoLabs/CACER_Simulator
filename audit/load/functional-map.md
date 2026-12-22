# LOAD Functional Map

| Field            | Value                                                                                                                                                                                                                                                            |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Section / scope  | `LOAD` - retained v1 appliance-level demand emulation, user profiles, and DSM optimizer                                                                                                                                                                        |
| Audit step(s)    | Steps 2–3: Execution and Data Flow Reconstruction; Obsolete and Non-Essential Code Identification                                                                                                                                                               |
| Owner / reviewer | Giulia Giacomini                                                                                                                                                                                                                                                 |
| Source baseline  | Git commit `78b40e4b64f0b9fa78ec01a18b8e1947920ad7c2`; LOAD executable source is unchanged from the reviewed Step 2 revision `f3c9c3aea4da9823455fd1022b34209369e7a0a3` and the approved Step 1 baseline commit `d3df39947264eabfadfe27d39160a7741dcabf62` |
| Environment      | Windows; approved `.venv` Python 3.11.9 baseline; configuration `config.yml`; retained load-emulator v1 workbooks and DSM optimizer data                                                                                                                     |
| Artifact status  | Reviewed; Step 2 gate confirmed `CONDITIONALLY COMPLETE` by Giulia Giacomini on 2026-12-21; Step 3 gate confirmed `COMPLETE` by Giulia Giacomini on 2026-12-22; post-gate `LOAD-D09` classified `REMOVE` by Giulia Giacomini during Step 5 |
| Last updated     | 2026-12-22                                                                                                                                                                                                                                                       |

## 1. Approved boundary and operating modes

The LOAD section includes:

- the retained v1 appliance-level emulator in `src/Functions_Load_Emulator_and_DSM.py`;
- selection of emulated users from the user registry;
- generation of ordinary and simple-DSM emulated profiles;
- the optional optimized-DSM adapter and optimizer under `files/energy/input/DSM_optimizer/`;
- the interface to the shared all-user profile builder in `src/Functions_General.py`.

The section does not own the canonical energy balance, HVAC addition, grid conversion, or reporting. Those are downstream consumers or separate sections.

The approved Step 1 reference case uses `delta_t: "15Min"`, `project_lifetime_yrs: 1`, the retained v1 workbook, `flag_DSM: true` for the configured DSM user, and the default wrapper flags in `run_load_emulator()`. It also runtime-confirms the ARERA provider for the active prosumer. Step 2 adds confirmed 15-minute real-profile and workbook-provider scenarios. Hourly execution remains blocked. Last-dictionary reuse and DSM are outside the minimum baseline; reduced-appliance mode is not a confirmed baseline path.

### Human baseline-scope decision

On 2026-12-21, the responsible researcher stated that DSM is not required for the minimum baseline and that its code is stale and incompletely integrated. This decision is recorded as `REQUIREMENT LOAD-REQ-01` and applies to both the simple-DSM branch and the optimized-DSM adapter. It authorizes identification and dependency analysis for later decluttering; it does **not** authorize deletion during this Step 2 audit.

On 2026-12-21, the responsible researcher additionally required seeded execution for the baseline and future regression evidence. This decision is recorded as `REQUIREMENT LOAD-REQ-02`; the current unseeded random generation is therefore a debugging candidate, not a reason to weaken baseline reproducibility requirements.

On 2026-12-21, the responsible researcher requested an additional baseline execution with `delta_t: "1H"`, including reporting of all encountered issues for later decluttering and debugging. This is recorded as `REQUIREMENT LOAD-REQ-03`. The approved 15-minute reference baseline remains unchanged; the 1-hour execution is an additional baseline mode and requires coordinated baseline-artifact amendment before it is treated as approved.

On 2026-12-21, the responsible researcher required the Step 2 baseline evidence to include the ARERA, real-profile, and workbook-based load providers, with encountered issues routed to later decluttering or debugging. This is recorded as `REQUIREMENT LOAD-REQ-04`. ARERA evidence is reused from the approved Step 1 baseline; isolated real-profile and workbook-provider executions were added during Step 2.

On 2026-12-21, the responsible researcher initially accepted the recommendation that reuse of previously generated appliance start-time dictionaries (`flag_last_dict=True`) was not required for the minimum baseline. This was recorded as `REQUIREMENT LOAD-REQ-05`. The later decision `LOAD-REQ-08` supersedes its decluttering implication: dictionary replay is a supported scenario alternative and must be preserved. Seeded execution under `LOAD-REQ-02`/`LOAD-B01` remains the required mechanism for reproducible baseline generation.

On 2026-12-21, the responsible researcher established the LOAD missing-data convention recorded as `REQUIREMENT LOAD-REQ-06`: numeric zero is a valid consumption value, while `NaN` values and absent expected timestamps represent missing data. Implementations and tests must not interpret zero as missing or silently replace missing data with zero. `LOAD-REQ-12` subsequently resolves the required response to detected missing data.

On 2026-12-22, the responsible researcher approved deletion of DSM and all code and data paths whose sole purpose is DSM, including simple DSM, optimized DSM, the DSM optimizer adapter/package, DSM-only output generation, and DSM-only persisted intermediates. This is recorded as `REQUIREMENT LOAD-REQ-07`. The decision authorizes later decluttering classification only; it does not authorize source deletion during this audit.

On 2026-12-22, the responsible researcher confirmed that `flag_last_dict=True` dictionary replay and `flag_all_appliance=False` reduced-appliance simulation are supported scenario alternatives and must not be treated as decluttering candidates. The researcher also confirmed that there are no external workflows using `extract_single_appliance_df()`, so its lack of any simulator caller is sufficient to classify it for later removal. This is recorded as `REQUIREMENT LOAD-REQ-08`.

On 2026-12-22, the responsible researcher accepted `LOAD-D06`, `LOAD-D07`, and `LOAD-D08` as later removal candidates. Together with the prior decisions for `LOAD-D01` and `LOAD-D05`, this resolves all Step 3 candidate-classification decisions. This is recorded as `REQUIREMENT LOAD-REQ-09`; it approves the register and Step 3 exit gate but does not authorize source or data deletion during the audit.

On 2026-12-22, the responsible researcher confirmed that all LOAD quantities consumed by the simulator are energy, never power. Values must represent energy per timestep: quarter-hourly values are expressed as `kWh` in the `15min` interval, and hourly values are expressed as `kWh`. This is recorded as `REQUIREMENT LOAD-REQ-10`. Implementation compliance and the cross-section `INT-02` contract remain subject to later verification.

On 2026-12-22, the responsible researcher defined the hourly aggregation rule as the sum of the four constituent quarter-hourly energy values:

$$
E_h = \sum_{j=0}^{3} E_{h,j}^{15\mathrm{min}}.
$$

This is recorded as `REQUIREMENT LOAD-REQ-11` and is the required basis for later hourly debugging and verification.

On 2026-12-22, the responsible researcher required `NaN` values and absent expected timestamps to raise a clear error instructing the user to complete or preprocess the input outside the simulator and rerun with complete data. The simulator must not impute, silently drop, or replace missing values with zero. This is recorded as `REQUIREMENT LOAD-REQ-12` and completes the handling policy left open by `LOAD-REQ-06`.

On 2026-12-22, the responsible researcher confirmed that the third-use branch in `create_single_user_load_profile()` is erroneous: it tests `start_time_3` but passes `start_time_2` to `add_appliance()`. This is recorded as `REQUIREMENT LOAD-REQ-13` for later debugging and reassessment during subsequent audit steps; no correction is authorized during the audit.

On 2026-12-22, the responsible researcher reported that some v1 LOAD input data derive from a prior paper published by the research centre, but that the source does not cover all inputs and has not yet been identified precisely. This is recorded as `REQUIREMENT LOAD-REQ-14`. Provenance remains open and must be revisited in subsequent audit steps without attributing undocumented inputs to that paper.

On 2026-12-22, the responsible researcher explicitly accepted unknown/partial LOAD input provenance as a recorded non-blocking limitation for Step 4 and confirmed the Step-4 gate as `CONDITIONALLY COMPLETE`. This is recorded as `REQUIREMENT LOAD-REQ-15`. Provenance remains open for subsequent audit steps, but no longer blocks technical closure of Step 4.

On 2026-12-22, the responsible researcher, acting as the authoritative
scientific source for LOAD, confirmed that the retained v1 appliance values use
the required timestep-energy units and are scientifically accepted for the
intended reference application. This is recorded as `REQUIREMENT LOAD-REQ-16`.
Unit or calibration questions must not be reopened without actual simulation
evidence of an inconsistency.

On 2026-12-22, the responsible researcher likewise confirmed the intended
15-minute and hourly LOAD semantics, including the four-quarter-hour summation
rule already recorded in `LOAD-REQ-11`. This is recorded as `REQUIREMENT
LOAD-REQ-17`. The scientific requirement is closed; the existing hourly
calendar/implementation failures remain debugging matters under `LOAD-B02` and
`LOAD-B04`.

On 2026-12-22, the responsible researcher confirmed that original-source
documentation exists for the LOAD providers and should be supplied by the end
of the later debugging phase. This is recorded as `REQUIREMENT LOAD-REQ-18`.
Its absence from the current repository is accepted for Step 5 and must not be
treated as evidence that the providers are scientifically unsuitable.

On 2026-12-22, the responsible researcher reaffirmed that missing-data handling
is already defined by `LOAD-REQ-12` and is to be implemented during debugging.
This is recorded as `REQUIREMENT LOAD-REQ-19`; Step 5 assesses the policy as
adequate and leaves implementation compliance to `LOAD-B05`.

On 2026-12-22, the responsible researcher placed detailed v1 source-to-input
provenance mapping on hold and required it to be revisited before the end of
the audit. This is recorded as `REQUIREMENT LOAD-REQ-20`. The item is a
non-blocking audit follow-up unless later evidence reveals an actual scientific
inconsistency.

On 2026-12-22, the responsible researcher decided that retained v1 should
remain a single fixed, fully equipped household archetype rather than gain
household/family ownership sampling during debugging. The unconsumed
`appliance_owner`, `appliance_availability`, `family_types`, and
`week_usage_probability_1` sheets are approved as later removal candidate
`LOAD-D09`, after any information needed for `LOAD-REQ-18`/`LOAD-REQ-20` is
preserved in authoritative documentation. This is recorded as `REQUIREMENT
LOAD-REQ-21`.

On 2026-12-22, the responsible researcher selected the low-complexity
activation improvement: retained v1 should use the existing weekday activation
probabilities for both washing machines and dishwashers rather than forcing
both appliances to run every day. This is recorded as `REQUIREMENT
LOAD-REQ-22` and debugging candidate `LOAD-B07`.

On 2026-12-22, the responsible researcher accepted independent appliance/user
sampling, fixed annual start-time distributions, and the existing maximum of
three daily activations as deliberate v1 simplifications unless simulation
evidence reveals a material inconsistency. This is recorded as `REQUIREMENT
LOAD-REQ-23`; no occupancy, correlation, seasonality, or expanded activation
feature is requested.

On 2026-12-22, the responsible researcher accepted omitted end-of-window
spillover as a sufficient approximation for the annual reference baseline.
Short-window simulations are not scientifically validated by this decision.
This is recorded as `REQUIREMENT LOAD-REQ-24`; exact boundary conservation is
not a debugging requirement unless short-run support is later required.

## 2. Entry points and execution sequence

### Static call/data graph

```text
0. Tutorial_CACER_simulator.ipynb
  -> run_load_emulator()                              [ENERGY wrapper]
     -> run_load_emulator_v1(False, False, True, True, True)
        -> registry_users YAML
        -> load_profile_emulator(...)
           -> generate_calendar_modified(...)
           -> create_all_user_appliance_start_time(...)
              -> create_appliance_start_time(...)
                 -> v1 appliance profile workbook
                 -> v1 usage-probability workbook
           -> create_all_user_load_profile(...)
              -> create_single_user_load_profile(...)
                 -> add_appliance(...)
           -> create_single_user_load_profile_df(...)
              -> emulated_load_profile.csv
        -> DSM_load_profile_emulator(...)              [if DSM registry list non-empty]
           -> create_all_user_appliance_DSM_start_time(...)
              -> reference start-time pickle
              -> DSM usage probabilities
           -> create_all_user_load_profile(...)
           -> create_single_user_load_profile_df(...)
              -> DSM_emulated_load_profile.csv
  -> load_profile_all_users()                          [GEN/shared builder]
     -> calendar.csv
     -> emulated_load_profile.csv for `emulated profile` users
     -> other configured profile providers where selected
     -> carichi.csv
  -> CACER_energy_flows()                              [ENERGY consumer]
     -> carichi.csv indexed by `datetime`
```

The graph is a static reconstruction from notebook calls and source imports. The ordinary v1 and simple-DSM branches are runtime-confirmed by the preserved baseline execution; individual internal calls were not separately instrumented.

### Entry-point evidence

| Entry / call                                         | Evidence                                                                          | Path status                                                          |
| ---------------------------------------------------- | --------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `run_load_emulator()`                              | `src/Functions_Energy_Model.py:1958-1967`                                       | Static and invoked by the main tutorial                              |
| `run_load_emulator_v1()`                           | `src/Functions_Load_Emulator_and_DSM.py:961-1024`                               | Runtime-confirmed through the approved main baseline                 |
| `load_profile_all_users()`                         | `src/Functions_General.py:795-895`; main tutorial call after emulation          | Runtime-confirmed through generated `carichi.csv`                  |
| `CACER_energy_flows()`                             | `src/Functions_Energy_Model.py:250-305`; main tutorial call after load assembly | Downstream consumer; runtime-confirmed in the complete main baseline |
| `create_optimal_appliance_start_time_dictionary()` | `src/Functions_Load_Emulator_and_DSM.py:1435-1485`                              | Static-only in this audit; no main tutorial call                     |

## 3. Internal execution and branch behavior

### Ordinary emulation

`run_load_emulator_v1()` loads the user registry and builds `emulated_users_list` from non-producer registry entries with `load_profile_id == "emulated profile"`. It separately builds `DSM_emulated_users_list` from entries with `flag_DSM == True` (`src/Functions_Load_Emulator_and_DSM.py:979-994`).

For each emulated user, `load_profile_emulator()` computes inclusive day count, creates a calendar, and either generates or imports appliance start-time dictionaries. With the baseline defaults, it generates start times using random weighted choices over 96 quarter-hour slots, with optional daily activation and up to three uses (`src/Functions_Load_Emulator_and_DSM.py:78-210`). It then aggregates the seven v1 appliance profiles, carries profiles across midnight, flattens day columns into one time series, and writes `config["filename_emulated_load_profile"]` (`src/Functions_Load_Emulator_and_DSM.py:307-598`).

### Simple DSM

When the DSM registry list is non-empty and `flag_optDSM` is false, `run_load_emulator_v1()` calls `DSM_load_profile_emulator()` (`src/Functions_Load_Emulator_and_DSM.py:1016-1023`). The DSM branch imports the ordinary start-time dictionary, replaces start times for the flexible `washing_machine` and `dish_washer` appliances using DSM probability tables, recreates the full appliance profile, and writes `config["filename_DSM_emulated_load_profile"]` (`src/Functions_Load_Emulator_and_DSM.py:612-798, 897-929`).

### All-user profile assembly

`load_profile_all_users()` obtains the shared calendar, identifies consuming user types, conditionally imports ARERA, real, and emulated profiles, and opens the configured workbook for other profile IDs (`src/Functions_General.py:795-874`). `load_profile_single_user()` selects the provider, applies weekly/yearly factors where relevant, applies `rand_factor` only to non-real/non-emulated providers, and returns a `datetime`-indexed `load_active_adjusted` series (`src/Functions_General.py:683-790`). The assembled columns are written to `config["filename_carichi"]` after helper columns are dropped (`src/Functions_General.py:875-895`).

### Downstream exchange

`CACER_energy_flows()` reads `config["filename_carichi"]` into `load_profiles` (`src/Functions_Energy_Model.py:301-302`). For consumer and prosumer user types, the load value at each timestep is used as `Eut`; the ENERGY section then calculates energy flows. The LOAD section does not write directly to the energy-flow CSVs.

## 4. Runtime-confirmed exchanges

The following diagnostic was run against the current worktree outputs:

```text
PowerShell Import-Csv inspection of:
files\energy\input\emulated_load_profile.csv
files\energy\input\DSM_emulated_load_profile.csv
files\energy\carichi.csv
```

Observed:

| Output                            |   Rows | Columns including `datetime` | First timestamp         | Last timestamp          |
| --------------------------------- | -----: | -----------------------------: | ----------------------- | ----------------------- |
| `emulated_load_profile.csv`     | 35,040 |                              2 | `2026-01-01 00:00:00` | `2026-12-31 23:45:00` |
| `DSM_emulated_load_profile.csv` | 35,040 |                              2 | `2026-01-01 00:00:00` | `2026-12-31 23:45:00` |
| `carichi.csv`                   | 35,040 |                              3 | `2026-01-01 00:00:00` | `2026-12-31 23:45:00` |

This confirms the expected annual 15-minute row count and datetime bounds for the preserved baseline outputs. It does not independently confirm numeric units, appliance energy conservation, random reproducibility, or that the DSM output is consumed downstream.

The preserved Step 1 baseline execution also records 28 main notebook cells with no errors and DSM output generation. Its execution used the approved baseline revision and no explicit random seed (`audit/reference-baseline.md`, `RUN-08`).

## 5. Input and output data flow register

| ID               | Producer / source                                  | Transformation in LOAD                                                                             | Output / consumer                                                  | Structure and known time semantics                                                                                                                                                                                                                     | Status                                                                        |
| ---------------- | -------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| `LOAD-DATA-01` | `config.yml`; user registry YAML                 | Select non-producer users with `load_profile_id == "emulated profile"` and optional `flag_DSM` | `run_load_emulator_v1()`                                         | Registry dictionaries; one configured user type can represent multiple users                                                                                                                                                                           | PASS for static trace                                                         |
| `LOAD-DATA-02` | v1 appliance workbook                              | Weighted start-time selection and appliance profile lookup                                         | Per-user daily 96-row DataFrames                                   | 96 quarter-hour slots; unit is `kWh/15min` under `LOAD-REQ-10`/`LOAD-REQ-16`                                                                                                                                                                      | PASS for scientific requirement; implementation inconsistency may reopen only with simulation evidence |
| `LOAD-DATA-03` | v1 usage-probability workbook and calendar         | Daily/weekly weighted activation and optional multi-use selection                                  | Start-time dictionaries                                            | Day-indexed DataFrames; calendar day order must match simulation days                                                                                                                                                                                  | PASS for static trace; runtime path confirmed                                 |
| `LOAD-DATA-04` | Start-time dictionaries and appliance profiles     | Shift profiles to selected starts; carry spillover across midnight; sum appliances                 | `all_user_load_profile_dict`                                     | Per-user daily matrix, 96 rows per day, then flattened                                                                                                                                                                                                 | PASS for static trace; numeric invariant open                                 |
| `LOAD-DATA-05` | Flattened per-user dictionaries                    | Concatenate each day and assign calendar datetime index                                            | `emulated_load_profile.csv` or `DSM_emulated_load_profile.csv` | One `datetime` column plus user columns; 35,040 rows for approved one-year 15-minute case                                                                                                                                                            | PASS, runtime-confirmed                                                       |
| `LOAD-DATA-06` | `emulated_load_profile.csv` plus other providers | Provider selection, optional weekly/yearly corrections, column merge                               | `carichi.csv`                                                    | One `datetime` index column plus consuming user-type columns                                                                                                                                                                                         | PASS, runtime-confirmed                                                       |
| `LOAD-DATA-07` | `carichi.csv`                                    | Read by ENERGY as `load_profiles[user]`                                                          | `CACER_energy_flows()`                                           | Timestep energy passed as `Eut`: `kWh/15min` at 15-minute resolution and `kWh` at hourly resolution under `LOAD-REQ-10`; zero is valid, while `NaN` and absent expected timestamps must raise an error under `LOAD-REQ-06`/`LOAD-REQ-12` | LOAD requirement resolved; implementation and cross-section verification open |
| `LOAD-DATA-08` | PV/immission profile and DSM optimizer data        | Optional `ott_year()` genetic optimization; optimized start-time adapter                         | Optimized start-time pickle and optional emulated profile          | 96 intervals/day; not part of approved minimum baseline                                                                                                                                                                                                | N/A for baseline; decluttering candidate `LOAD-D01`                         |

## 6. Configuration-dependent and unresolved paths

| Path / question                | Evidence                                                                                                                                                                                         | Classification and impact                                                                                                                                                                                                |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `delta_t == "1H"`            | `config.yml` permits `"1H"`; emulator allocates and samples fixed 96 quarter-hour slots (`Functions_Load_Emulator_and_DSM.py:307-308`, `create_appliance_start_time`)                    | `LOAD-REQ-03` and `LOAD-REQ-11` require an hourly mode formed by summing each four quarter-hourly energy values. The current implementation remains a debugging/verification target.                                 |
| `flag_last_dict=True`        | `load_profile_emulator()` imports `all_user_appliance_start_time_dict.pkl` without validating calendar, users, timestep, workbook inputs, or emulator version                                | Supported scenario alternative under `LOAD-REQ-08`; preserve the branch and persisted dictionary. Compatibility validation remains a later verification/debugging concern, not a decluttering candidate.               |
| `flag_optDSM=True`           | `load_profile_emulator()` imports `opt_DSM_all_user_appliance_start_time_dict.pkl`                                                                                                           | Outside the minimum baseline under `LOAD-REQ-01`; identify its file, callers, and persistence dependencies under `LOAD-D01` before any removal decision.                                                             |
| `ott_year()` / optimized DSM | Imported by the LOAD module and called from `create_optimal_appliance_start_time_dictionary()`, but no call from the main baseline wrapper                                                     | Outside the minimum baseline under `LOAD-REQ-01`; the unused/incompletely integrated path is included in `LOAD-D01`. The optimizer uses hard-coded `96` intervals and `3` kW assumptions.                        |
| DSM output consumption         | DSM CSV is written by the emulator, while `load_profile_all_users()` imports `filename_emulated_load_profile`, not `filename_DSM_emulated_load_profile` (`Functions_General.py:858-860`) | Not a baseline blocker under `LOAD-REQ-01`. The incomplete integration supports decluttering candidate `LOAD-D01`; deletion remains subject to Step 3 dependency checks.                                             |
| Other provider branches        | ARERA, real profile, and workbook branches in `load_profile_single_user()`                                                                                                                     | Runtime-confirmed in the defined 15-minute provider scenarios (`LOAD-RUN-02` through `LOAD-RUN-04`). Their scientific adequacy, units, and source representativeness remain outside the Step 2 execution conclusion. |
| Randomness and replay          | `random.choices()` and `np.random.uniform()` are used; no seed is configured                                                                                                                 | Requirement `LOAD-REQ-02` established. Missing seed is debugging candidate `LOAD-B01`; deterministic numeric regression remains unavailable until implemented and verified.                                          |

## 7. Preliminary contract comparison

- `INT-02` is traceable from the emulator to `carichi.csv` and ENERGY. `LOAD-REQ-10` resolves the LOAD-side intended semantics as energy per timestep (`kWh/15min` at quarter-hourly resolution and `kWh` at hourly resolution), never power. Source-data and implementation compliance and the ENERGY/GRID consumer interpretation remain pending joint verification.
- The approved baseline's 15-minute calendar and observed output lengths are consistent with the preliminary time convention.
- The DSM branch produces a separate persisted CSV, but the normal all-user assembly path reads the ordinary emulated CSV. Under `LOAD-REQ-01`, this is treated as evidence of stale/incomplete functionality to assess during decluttering, not as a baseline defect requiring integration.
- `LOAD-REQ-06` and `LOAD-REQ-12` resolve both semantics and handling: zero is valid; `NaN` and absent expected timestamps are missing and must raise a clear error directing the user to provide complete externally prepared data.
- The observed baseline and provider outputs have the expected rectangular shape; `LOAD-RUN-03` and `LOAD-RUN-04` additionally confirmed zero blank load values, but no systematic `NaN`/missing-timestamp rejection diagnostic has been executed.

## 8. Decluttering candidates identified for later assessment

| ID           | Candidate                                                                                                                                                                       | Evidence                                                                                                                                                                                                                                                                              | Classification       | Dependencies and required checks                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-D01` | Simple DSM branch, DSM output generation, DSM-specific start-time generation, optimized DSM adapter, and optimizer package                                                      | `LOAD-REQ-01` and now explicit `LOAD-REQ-07`; simple DSM is reachable from registry flags, while optimized DSM is reachable only through optional flags/helper calls. Repository search found no notebook or source call to `create_optimal_appliance_start_time_dictionary()`. | `REMOVE` candidate | Later decluttering must remove the simple-DSM branch, `DSM_load_profile_emulator()`, `create_all_user_appliance_DSM_start_time()`, `flag_DSM`/`flag_optDSM` control paths, `create_optimal_appliance_start_time_dictionary()`, the optimizer import/package, DSM-only output/pickle paths, and DSM-only configuration/registry references. Preserve ordinary v1 generation and `filename_emulated_load_profile`; verify the 15-minute baseline and provider scenarios after removal. No further scope decision is pending. |
| `LOAD-D05` | Unreferenced `extract_single_appliance_df()` helper                                                                                                                           | Definition at `src/Functions_Load_Emulator_and_DSM.py:1541`; no repository caller was found, and `LOAD-REQ-08` confirms that no external workflow uses it.                                                                                                                        | `REMOVE` candidate | Remove the helper during later decluttering. Verify module import and the retained v1 tutorial workflow; no replacement is required because the function has no supported consumer. No further usage decision is pending.                                                                                                                                                                                                                                                                                                              |
| `LOAD-D06` | Duplicate and unused imports in `Functions_Load_Emulator_and_DSM.py` (`numpy` and `simple_colors` imported twice; `date` and `holidays` have no in-module references) | Direct source inspection and symbol search show duplicate imports and no uses for `date` or `holidays`; functional calls use `datetime`, `calendar`, and `warnings` instead.                                                                                                | `REMOVE` candidate | Apply only as a later language/decluttering change. Verify import smoke tests and the main/v1 load tutorial paths; this candidate has no intended computational behavior.                                                                                                                                                                                                                                                                                                                                                              |
| `LOAD-D07` | Retained `input_emulator_v2` workbook tree                                                                                                                                    | The tracked v2 files under `files/energy/input/load_emulator/input_emulator_v2/` have no source, notebook, configuration, or audit-map references. The executable LOAD path imports only the v1 workbook keys.                                                                      | `REMOVE` candidate | Confirm no external data-delivery contract requires the files, then remove the obsolete inputs without changing v1 configuration. Verify package import, v1 tutorial execution, and the approved 15-minute provider scenarios.                                                                                                                                                                                                                                                                                                         |
| `LOAD-D08` | Tracked Python bytecode under `files/energy/input/DSM_optimizer/**/__pycache__/`                                                                                              | `git ls-files` shows `.pyc` artifacts, while the optimizer source imports `.py` modules and no runtime contract requires committed bytecode.                                                                                                                                    | `REMOVE` candidate | Confirm repository policy for generated artifacts and remove only tracked bytecode in a later decluttering change. Because `LOAD-D01` is approved for deletion, no optimizer import verification is required after the DSM removal; verify that the retained v1 package imports cleanly instead.                                                                                                                                                                                                                                     |
| `LOAD-D09` | Unconsumed v1 probability-workbook sheets: `appliance_owner`, `appliance_availability`, `family_types`, and `week_usage_probability_1` | Repository-wide source search found no reader or symbol reference for these sheets. The retained v1 path reads only `daily_usage_probability`, `num_of_uses`, `week_usage_probability`, and, for DSM, `daily_usage_probability_DSM`. Git history search found no evidence that the retained Python implementation consumed the four sheets. `LOAD-REQ-21` confirms that household heterogeneity will not be integrated into retained v1. | `REMOVE` candidate | Before removal, preserve any source/provenance information needed by `LOAD-REQ-18`/`LOAD-REQ-20` in authoritative documentation. Verify that the retained v1 workbook sheets still load and that ordinary seeded 15-minute emulation remains unchanged. |

## 9. Debugging handoff candidates

| ID           | Requirement / current behavior                                                                                                                                                                                                           | Recommended later action                                                                                                                                                                                                   | Acceptance criteria                                                                                                                                                                                                                                                                                                                         | Status                                                                                      |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `LOAD-B01` | `LOAD-REQ-02`; appliance start times use Python and NumPy random generators without a configured seed                                                                                                                                  | Add a documented seed policy and ensure all LOAD randomness uses the controlled seed source without changing the intended stochastic distributions                                                                         | Repeated seeded baseline executions produce identical load outputs and preserved shape/time alignment; unseeded behavior remains an explicit alternative if retained                                                                                                                                                                        | Candidate only; no code change authorized by Step 2                                         |
| `LOAD-B02` | `LOAD-REQ-03` / `LOAD-F01`; the 1-hour run fails in `generate_calendar()` because day counts are divided by the fixed value `96` and 96-value tariff profiles are concatenated even when the calendar has 24 hourly rows per day | During debugging, make tariff-band construction explicitly respect the configured timestep while preserving the established 15-minute calendar semantics                                                                   | With `delta_t: "1H"`, `generate_calendar()` returns 8,760 ordered hourly rows for 2026 with one valid `fascia` per timestamp and no length mismatch; the existing 35,040-row 15-minute calendar remains unchanged. Rerunning `LOAD-RUN-01` must advance beyond calendar generation so LOAD-specific hourly behavior can be assessed | Confirmed debugging candidate; cross-section ownership is GEN with LOAD/ENERGY verification |
| `LOAD-B03` | `LOAD-REQ-04` / `LOAD-F02`; `load_profile_single_user()` requires `config["filename_load"]` for the real-profile provider, but the committed `config.yml` does not define that key                                             | Add an explicit, documented real-profile input contract and configuration entry, with pre-execution validation of file existence, `datetime` index, required user columns, coverage, timestep, units, and missing values | A committed real-profile baseline configuration runs without temporary configuration injection; invalid or incomplete inputs fail before profile assembly with a clear error; the valid provider baseline continues to produce a complete aligned `carichi.csv`                                                                           | Confirmed debugging candidate; LOAD/GEN configuration interface                             |
| `LOAD-B04` | `LOAD-REQ-10`/`LOAD-REQ-11`; LOAD quantities must be timestep energy, and hourly energy must equal the sum of four quarter-hourly values, while the emulator currently constructs fixed 96-slot output                               | Implement and validate explicit timestep-energy semantics and four-to-one hourly aggregation after the shared hourly calendar blocker is corrected                                                                         | For every complete hour, the hourly value equals the sum of its four ordered 15-minute `kWh/15min` values within justified numerical tolerance; annual hourly output has 8,760 rows for 2026; no path interprets the values as kW                                                                                                         | Confirmed future debugging candidate; LOAD with GEN/ENERGY interface verification           |
| `LOAD-B05` | `LOAD-REQ-06`/`LOAD-REQ-12`; zero is valid, while NaNs and absent expected timestamps are missing and must not be silently repaired                                                                                                  | Validate completeness before profile assembly and raise an actionable error directing the user to preprocess data outside the simulator                                                                                    | A zero-valued complete profile is accepted; any NaN or missing expected timestamp fails before simulation consumption with a message identifying the input and instructing the user to supply complete data; no imputation or zero fill occurs                                                                                              | Confirmed future debugging candidate; applies to every LOAD provider                        |
| `LOAD-B06` | `LOAD-REQ-13`; the third-use branch checks `start_time_3` but passes `start_time_2` to `add_appliance()`                                                                                                                         | During debugging, pass the third sampled start time for the third activation and preserve independent midnight spillover                                                                                                   | With deterministic distinct starts (for example slots 10, 30, and 60), exactly one appliance cycle appears at each start, including correct spillover; a temporal-profile assertion, not total energy alone, verifies the fix                                                                                                               | Confirmed future debugging candidate; reassess in Steps 6–8 before intervention approval   |
| `LOAD-B07` | `LOAD-REQ-22`; the default wrapper sets `flag_daily_activation=True`, which bypasses weekday activation probabilities and makes washing machines and dishwashers run at least once every day; when probabilistic activation is enabled, only washing machines consume `week_usage_probability` even though that sheet also contains a dishwasher row | Make activation semantics explicit and apply the existing weekday-category activation probabilities to both washing machines and dishwashers, without adding household composition, occupancy, correlation, or seasonal models | For deterministic random draws, each flexible appliance activates or remains off according to its configured `Working_day`/`Saturday`/`Sunday` probability; inactive days contribute zero cycles; active days retain the accepted one-to-three-use distribution; other appliances and supported scenario flags remain unchanged | Confirmed debugging candidate; low-complexity scientific correction |

## 10. Additional baseline execution and issue-capture handoff

The 1-hour execution requested by `LOAD-REQ-03` uses the same approved inputs and environment as the 15-minute reference case, changes only `config["delta_t"]` to `"1H"`, and preserves a separate log so it cannot be confused with the approved 15-minute results.

The execution record should capture, at minimum:

- configuration and source revision;
- every failure, warning, assertion, missing-file condition, shape mismatch, timestamp/index mismatch, and unit or aggregation discrepancy;
- the first failing entry point and relevant call/data path;
- whether the issue is baseline-blocking, a decluttering candidate, a debugging candidate, or an intentional unsupported mode;
- proposed stable finding ID, affected files/functions, and preservation or acceptance test.

Issues found in this run must be linked to later candidates, rather than silently folded into the 15-minute conclusions. Candidate IDs should use the `LOAD-Dxx` or `LOAD-Bxx` namespaces after evidence review.

### Executed 1-hour diagnostic

The requested diagnostic was executed on 2026-12-21 against commit `f3c9c3aea4da9823455fd1022b34209369e7a0a3` using the approved `.venv` Python 3.11.9 environment. The command temporarily changed only `config.yml:delta_t` from `"15Min"` to `"1H"` and executed `0. Tutorial_CACER_simulator.ipynb` with nbconvert; the original configuration and generated `files` tree were restored after the run.

| Diagnostic                             | Expected                                                                                       | Observed                                                                                                                                                                                                                                                                                                                    | Evidence                                                                                                                                     |
| -------------------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-RUN-01` - 1-hour main baseline | Calendar generation completes and reaches the LOAD entry points, producing hourly load outputs | `FAIL`: execution stopped in notebook cell `generate_calendar()` before any LOAD function ran. `generate_calendar()` attempted to insert 1,152 fascia values into a 1,224-row Monday frame, raising `ValueError: Length of values (1152) does not match length of index (1224)` at `src/Functions_General.py:230` | Runtime log: `C:\Users\Giacomini\.copilot\session-state\46720e75-1a70-4ac1-b5f2-c0c4953e18e1\files\hourly-baseline\hourly-execution-2.log` |

This is a confirmed runtime blocker for the requested 1-hour mode, but the failure occurs in the shared GEN calendar producer rather than in LOAD. The implementation computes weekday counts by dividing the number of calendar rows by the hard-coded quarter-hour value `96` (`src/Functions_General.py:191-197`) and then concatenates 96-value daily tariff profiles (`src/Functions_General.py:209-230`). For the hourly Monday subset, 1,224 rows correspond to 51 days × 24 hours, but `int(1224 / 96)` yields 12 repetitions and therefore only 1,152 tariff values. This directly explains the observed mismatch.

The most plausible alternative explanations were checked: the only configuration change was `delta_t`, the run used the approved revision and environment, and the 15-minute configuration/output tree was restored afterward. The run also emitted a Windows ZMQ `RuntimeWarning` stating that the Proactor event loop lacks `add_reader`; execution continued past that warning, so it is recorded as a non-blocking notebook-environment warning rather than a simulator defect.

| Finding      | Classification                                                       | Impact                                                                                            | Later action                                                                                                                                       |
| ------------ | -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-F01` | Confirmed functional/integration finding; upstream GEN calendar path | The requested 1-hour baseline cannot reach LOAD, ENERGY, reporting, or issue discovery downstream | Debug through `LOAD-B02`, then rerun `LOAD-RUN-01`. The audit records the required outcome but does not authorize or implement the correction. |

## 11. Provider baseline executions and confirmed conclusions

### Scenario definitions

All provider scenarios used `delta_t: "15Min"`, the approved commit/environment, and the complete main simulator notebook including reporting. Temporary inputs and generated outputs were isolated and the approved `config.yml`, `users CACER.xlsx`, and `files` tree were restored after each run.

| Scenario        | Provider selection                                                                                                        | Input used                                                                                                                                                                                  | Scope limitation                                                                                                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-RUN-02` | ARERA for `household_small_prosumer`                                                                                    | `files/energy/input/prelievo_orario_ARERA.csv`, selected by the approved registry and `config.yml`                                                                                      | Reuses the approved Step 1 complete baseline (`RUN-08`); confirms execution, not independent ARERA provenance or scientific suitability                                              |
| `LOAD-RUN-03` | `real profile` for `household_small_1`; ARERA retained for `household_small_prosumer`                               | Preserved copy of the Step 1 baseline `files/energy/carichi.csv`, SHA-256 `9A9D0038FA4E87FA75FAC95887EC35CF0CA4A73D3C4AB80CC7A1980C2768328F`; temporary `filename_load` configuration | Exercises the real-profile code path with a structurally valid repository-derived fixture; does not establish an authoritative external real-profile dataset or provenance             |
| `LOAD-RUN-04` | Workbook sheet `utenza_condominiale_piccola` for `household_small_1`; ARERA retained for `household_small_prosumer` | Existing `files/energy/input/curve_carico_input.xlsx` sheet                                                                                                                               | Exercises workbook selection and complete integration; the selected sheet is an operational fixture, not a claim that condominium data scientifically represents `household_small_1` |

### Runtime results

| Diagnostic                              | Result   | Observed output                                                                                                                                                                                                                                                                        | Evidence                                                                                                                                                                                                                                |
| --------------------------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-RUN-02` - ARERA provider        | `PASS` | Approved Step 1 main baseline completed 28 code cells with no error outputs and generated reporting; registry confirms the active prosumer uses `load_profile_id: arera`                                                                                                             | `audit/reference-baseline.md` `RUN-08`; `files/registry_user_types.yml`; preserved Step 1 notebook                                                                                                                                |
| `LOAD-RUN-03` - real-profile provider | `PASS` | 28/28 code cells executed, no error outputs, `user created` reported `real profile`, load export and report export completed. Preserved `carichi.csv`: 35,040 rows, two user columns, timestamps `2026-01-01 00:00:00` through `2026-12-31 23:45:00`, zero blank load values | Notebook SHA-256 `894FF23078F961DE2CB2B9332956EE745E00B910DEE850979A71B4D78ACA3489`; output SHA-256 `5E4CCAB433B722E3E02FEE1E6BACEBD496EB9C20F0CC56FD9BF121A2EDB2C706`; evidence under the session `provider-baselines` directory |
| `LOAD-RUN-04` - workbook provider     | `PASS` | 28/28 code cells executed, no error outputs, `user created` reported `utenza_condominiale_piccola`, load export and report export completed. Preserved `carichi.csv`: 35,040 rows, two user columns, same complete timestamp range, zero blank load values                       | Notebook SHA-256 `2F9E9E9C1E21410969879CD951685AF6576A2F8DD4EB786D697A4E3DC1A95D0D`; output SHA-256 `E7F2D1B6CE79DC941F6A625189280551B520C5CBD14B6EF09B84944B72CADD01`; evidence under the session `provider-baselines` directory |

Both new executions emitted the same Windows ZMQ Proactor `RuntimeWarning` observed in the hourly diagnostic. Execution continued through report export, so this remains a non-blocking notebook-environment warning rather than a simulator finding.

### Provider findings and Step 2 conclusions

| Finding      | Status and evidence                                                                                                                                                                                                                    | Impact                                                                                                                                                                                            | Handoff                                                                                                                                               |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `LOAD-F02` | Confirmed configuration/interface defect: `src/Functions_General.py:847` reads `config["filename_load"]`, while committed `config.yml` has no `filename_load` entry. `LOAD-RUN-03` required temporary injection of that key. | The real-profile implementation runs with a valid fixture but is not reproducibly selectable from the committed baseline configuration alone.                                                     | Debug through `LOAD-B03`; retain the successful fixture-backed run as execution evidence, not as evidence of input provenance.                      |
| `LOAD-F03` | Confirmed provider execution result: ARERA, real-profile, and workbook providers all reach complete `carichi.csv`, ENERGY/FIN processing, and report export in the defined 15-minute scenarios.                                      | These three provider paths are included in the confirmed Step 2 execution conclusions. This does not establish scientific adequacy, unit correctness, or representativeness of their source data. | Preserve all three scenarios as later integration/regression requirements; supply authoritative real-profile data during input-provenance assessment. |

## 12. Step 2 checklist status

| Check                                                                    | Status | Evidence / limitation                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| ------------------------------------------------------------------------ | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Trace entry points to section and downstream consumers                   | PASS   | Main tutorial calls `run_load_emulator()` and `load_profile_all_users()`; ENERGY reads `carichi.csv`                                                                                                                                                                                                                                                                                                                                                         |
| Map internal calls, callers, callees, and configuration branches         | PASS   | Ordinary, provider-selection, reuse, and DSM branches documented; reuse and DSM are explicitly outside the minimum baseline                                                                                                                                                                                                                                                                                                                                        |
| Build useful call graph; distinguish static and runtime paths            | PASS   | Static graph is separated from preserved baseline execution evidence                                                                                                                                                                                                                                                                                                                                                                                               |
| Identify alternative implementations/provider selection/dynamic dispatch | PASS   | v1 emulator and ARERA/real/workbook providers identified; all three requested non-emulator providers are runtime-confirmed by `LOAD-RUN-02` through `LOAD-RUN-04`; DSM is out of minimum baseline                                                                                                                                                                                                                                                              |
| Identify loops/repeated timestep execution/unresolved reachability       | PASS   | Day/user/appliance loops and 96-slot construction documented; replay and reduced-appliance alternatives are preserved under `LOAD-REQ-08`, DSM is assigned to `LOAD-D01`, and `LOAD-RUN-01` confirms the 1-hour path is blocked upstream before LOAD                                                                                                                                                                                                         |
| Trace main inputs to producers and outputs to consumers                  | PASS   | Registry/workbooks/probabilities -> CSV -> `carichi.csv` -> ENERGY trace documented                                                                                                                                                                                                                                                                                                                                                                              |
| Record structures, transformations, units, and time conventions          | PASS   | Structures and 15-minute indexing are traceable; units are confirmed by `LOAD-REQ-10`/`LOAD-REQ-16`, and missing-data semantics and response are confirmed by `LOAD-REQ-06`/`LOAD-REQ-12`. Implementation remains assigned to later verification/debugging. |
| Identify shared-state mutations                                          | PASS   | Pickle/CSV persistence, module globals in shared profile builder, and overwrite behavior are identified                                                                                                                                                                                                                                                                                                                                                            |
| Compare with preliminary interface contracts                             | ISSUE  | `INT-01`/`INT-02` hourly execution is blocked by `LOAD-F01`; real-profile configuration is incomplete under `LOAD-F02`. `LOAD-REQ-10`–`LOAD-REQ-12` now resolve intended timestep-energy units, hourly aggregation, and missing-data handling; implementation compliance and consumer interpretation remain open for later verification. ARERA/real/workbook 15-minute exchanges are runtime-confirmed. DSM is out of baseline under `LOAD-REQ-01`. |

## 13. Unresolved paths and handoff

1. LOAD, GEN, and ENERGY owners must confirm whether the v1 emulator is intended to support `delta_t: "1H"`; current code evidence is centered on 96 quarter-hour slots.
2. LOAD and ENERGY owners must confirm the unit of each profile column and approve the handling policy for missing data at `INT-02`; semantic classification is fixed by `LOAD-REQ-06`.
3. Step 3 assessed `LOAD-D01` dependencies and defined preservation checks; `LOAD-REQ-07` now authorizes the later deletion classification for DSM and all DSM-only paths, but does not authorize source changes in this audit.
4. Address `LOAD-B02` during debugging and rerun `LOAD-RUN-01`; route any downstream 1-hour issues to stable decluttering/debugging candidates.
5. Later verification should independently check appliance-profile energy conservation across midnight, output alignment with the generated calendar, and seeded reproducibility after `LOAD-B01`. Those checks are not executed as part of this Step 2 deliverable.
6. Address `LOAD-B03` and identify an authoritative real-profile dataset and provenance before treating `LOAD-RUN-03` as a scientific rather than structural/provider-path baseline.
7. Preserve `LOAD-RUN-02`, `LOAD-RUN-03`, and `LOAD-RUN-04` as required provider integration/regression scenarios.
8. `LOAD-REQ-08` supersedes the earlier replay decluttering recommendation: `flag_last_dict`, `flag_all_appliance`, and the persisted start-time dictionary required for replay are supported scenario functionality and have been removed from the Decluttering Candidate Register.

## 14. Human exit-gate decision

On 2026-12-21, Giulia Giacomini confirmed LOAD Step 2 as **CONDITIONALLY COMPLETE**. The retained-v1 and ARERA paths from Step 1 plus the real-profile and workbook-provider paths executed in Step 2 are confirmed for the defined 15-minute scenarios through report export (`LOAD-F03`).

The following conclusions are explicitly withheld:

1. **Hourly-mode support:** no conclusion that `delta_t: "1H"` is supported until `LOAD-F01`/`LOAD-B02` is corrected and `LOAD-RUN-01` is rerun through the LOAD path.
2. **Load-unit interface:** no approval of the exact load unit or cross-section interpretation until LOAD and ENERGY reconcile `INT-02`.
3. **Missing-data handling:** `LOAD-REQ-06` defines zero/`NaN`/missing-timestamp semantics, but no rejection, interpolation, or other preprocessing policy is approved.
4. **Real-profile baseline readiness:** no conclusion that real-profile selection is committed and reproducible until `LOAD-F02`/`LOAD-B03` is addressed.
5. **Real-profile scientific suitability:** no approval of data provenance or representativeness until an authoritative real-profile dataset is identified and assessed.

This list records the historical Step-2 gate. Later decisions supersede items
2, 3, and 5 for scientific-requirement purposes: `LOAD-REQ-16`/`LOAD-REQ-17`
confirm units and temporal semantics, `LOAD-REQ-18` accepts provider
suitability with documentation due by the end of debugging, and
`LOAD-REQ-19` confirms the missing-data policy while retaining its
implementation under `LOAD-B05`. The implementation findings themselves
remain active.

DSM remains outside the minimum baseline under `LOAD-REQ-01` and is approved for later deletion under `LOAD-REQ-07` and `LOAD-D01`. The ordinary start-time dictionary and its `flag_last_dict` replay path are preserved under `LOAD-REQ-08`; seeded execution under `LOAD-REQ-02`/`LOAD-B01` remains the required reproducibility mechanism for newly generated baseline profiles.

This gate confirmation approves the accuracy and technical completion status of the Step 2 artifact. It does not approve the five withheld conclusions, authorize decluttering/debugging changes, or by itself authorize a subsequent audit step.

## 15. Step 3 checklist status

| Check                                                                                                      | Status   | Evidence / limitation                                                                                                                                                                                                                                                                             |
| ---------------------------------------------------------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Identify apparently unused functions, classes, scripts, imports, parameters, and intermediate results      | `PASS` | Candidate register covers the unreferenced helper, duplicate/unused imports, v2 input tree, tracked bytecode, DSM/optimizer paths, and the post-gate unconsumed v1 workbook sheets in `LOAD-D09`. Replay and reduced-appliance modes remain supported alternatives. |
| Check potential dynamic, test, external, and alternate-mode references before declaring a component unused | `PASS` | Repository-wide search covered Python, notebooks, YAML, Markdown, and tracked LOAD inputs. `LOAD-REQ-08` resolves the external-usage question for `extract_single_appliance_df()` and preserves the two supported scenario alternatives.                                                      |
| Identify legacy/superseded implementations and multiple implementations; assess scientific equivalence     | `PASS` | The retained v1 path is the only executable load-emulator implementation referenced by source/configuration; the tracked v2 workbook tree is unreferenced and is classified separately. DSM/simple and optimized branches are alternatives, not claimed scientifically equivalent to ordinary v1. |
| Identify optional, experimental, incomplete, or out-of-baseline features and confirm baseline relevance    | `PASS` | `LOAD-REQ-01` and `LOAD-REQ-05` establish DSM and exact schedule replay as outside the minimum baseline; reduced-appliance and optimized paths remain optional/uncertain rather than removed.                                                                                                 |
| Identify removal dependencies, risks, and checks needed to protect required behavior                       | `PASS` | Each candidate records dependencies and preservation checks. The decisive dependency is the ordinary start-time pickle, which is still consumed by DSM and optimized-DSM paths.                                                                                                                   |

## 16. Step 3 revision and evidence note

The reviewed Step 2 artifact recorded commit `f3c9c3aea4da9823455fd1022b34209369e7a0a3`. This Step 3 assessment was performed at commit `78b40e4b64f0b9fa78ec01a18b8e1947920ad7c2`, which adds the Step 2 functional-map artifact but does not change the LOAD source, configuration, notebooks, or optimizer files. The source baseline is therefore unchanged for the candidate evidence; the artifact itself is updated to record the current analyzed revision.

Evidence used for the Step 3 classification:

- `CODE`: `src/Functions_Load_Emulator_and_DSM.py:18-19, 212-598, 612-1023, 1435-1518, 1541-1807`; `src/Functions_Energy_Model.py:1960-1967`; `src/Functions_General.py:795-895`; `files/energy/input/DSM_optimizer/main.py:1-104`.
- `CODE`: repository-wide symbol/reference search across `*.py`, `*.ipynb`, `*.yml`, and `*.md`.
- `REQUIREMENT`: `LOAD-REQ-01` and `LOAD-REQ-05` recorded in this artifact and accepted by the responsible researcher on 2026-12-21; `LOAD-REQ-07` through `LOAD-REQ-09` recorded from the responsible researcher's explicit decisions on 2026-12-22.
- `RUNTIME`: preserved Step 2 baseline records for ordinary v1, simple DSM, and provider scenarios; no new runtime execution was required to classify static removal candidates.

No candidate is a confirmed functional defect. `REMOVE` means a later removal candidate with the stated prerequisites, not an authorized deletion.

## 17. Step 3 handoff and exit gate

**Historical status: COMPLETE — confirmed by responsible researcher Giulia
Giacomini on 2026-12-22.** The originally reviewed register remains approved:
`LOAD-REQ-07` makes `LOAD-D01` a definite later-deletion candidate;
`LOAD-REQ-08` preserves replay and reduced-appliance functionality and makes
`LOAD-D05` a definite later-deletion candidate; `LOAD-REQ-09` accepts
`LOAD-D06`, `LOAD-D07`, and `LOAD-D08`.

**Post-gate addendum:** Step 5 identified `LOAD-D09`, the unconsumed
household/family/ownership workbook sheets. `LOAD-REQ-21` classifies them as a
later `REMOVE` candidate after required provenance information is preserved.
This targeted addendum does not invalidate the classifications of `LOAD-D01`
and `LOAD-D05`–`LOAD-D08`.

Human decisions:

1. Preserve replay and reduced-appliance modes under `LOAD-REQ-08`.
2. Remove `LOAD-D01` during later decluttering while preserving the ordinary dictionary replay path.
3. Remove `LOAD-D05` during later decluttering.
4. Remove `LOAD-D06`, `LOAD-D07`, and `LOAD-D08` during later decluttering under `LOAD-REQ-09`.
5. Remove `LOAD-D09` during later decluttering after preserving required provenance information under `LOAD-REQ-18`/`LOAD-REQ-20`.

Recommended next step: use this approved register to scope separately authorized decluttering actions and execute their recorded preservation checks. Completing Step 3 does not itself authorize source or data deletion or automatically advance to another audit step.

# LOAD Intervention Plan

| Field | Value |
|---|---|
| Section / scope | `LOAD` - retained v1 appliance emulation, provider assembly, and LOAD-to-ENERGY handoff |
| Audit step(s) | Step 8: Intervention Planning |
| Owner / reviewer | Giulia Giacomini; Step 8 gate reviewed and confirmed on 2026-12-22 |
| Source baseline | Git commit `e5d1d54c8b299d699cb080eb34cb5d4ce970f8cd`; simulator source unchanged during this audit step |
| Environment | Windows; approved `.venv` Python 3.11.9 baseline; `config.yml`; retained v1 inputs and preserved Step 1–7 evidence |
| Artifact status | Reviewed; Step 8 gate confirmed `COMPLETE` by Giulia Giacomini on 2026-12-22; recommendations remain unapproved code changes |
| Last updated | 2026-12-22 |

This plan converts the findings in
[verification-findings.md](verification-findings.md), the candidates in
[functional-map.md](functional-map.md), and the accepted scientific scope in
[scientific-models.md](scientific-models.md) into later-phase work. It does not
modify source code, remove files, or authorize an intervention.

Priority meanings:

- **P0:** integrity or execution blocker for an approved scenario.
- **P1:** required correction or reproducibility work needed before systematic
  regression acceptance.
- **P2:** bounded cleanup, documentation, or standardization that does not
  block the approved 15-minute baseline.

## 1. Decluttering backlog

### `LOAD-D01` - Remove DSM-only implementation and data paths

| Field | Plan |
|---|---|
| Linked requirement | `LOAD-REQ-01`, `LOAD-REQ-07`; DSM is outside the retained baseline and approved for later removal |
| Current / expected | Simple and optimized DSM branches, optimizer imports/package, DSM-only outputs, pickles, flags, and configuration references remain present. Retained v1 ordinary emulation must remain without DSM dependencies. |
| Affected scope | `src/Functions_Load_Emulator_and_DSM.py`; `files/energy/input/DSM_optimizer/`; DSM-only configuration, registry, workbook sheets, output files, and tutorial references |
| Recommended action / priority | **P1:** remove the complete DSM dependency chain in one coordinated decluttering change; do not partially retain dead adapters or imports. |
| Acceptance / verification | Retained LOAD module imports without the optimizer package; ordinary emulated, replay, reduced-appliance, ARERA, real-profile, and workbook scenarios remain reachable; `LOAD-T13` and `LOAD-T18` pass; no DSM-only configured path or tracked bytecode remains. |
| Dependencies / risks | Preserve ordinary start-time dictionaries and `flag_last_dict`; distinguish DSM-only workbook data from ordinary weekday probabilities. Coordinate with `LOAD-D08`. Approval status: candidate classified `REMOVE`, execution not authorized. |

### `LOAD-D05` - Remove `extract_single_appliance_df()`

| Field | Plan |
|---|---|
| Linked requirement | `LOAD-REQ-08`; no supported external caller exists |
| Current / expected | Unreferenced helper remains in the LOAD module. Expected state has no unused helper and no behavioral change. |
| Affected scope | `src/Functions_Load_Emulator_and_DSM.py:1541` and any documentation reference discovered during implementation |
| Recommended action / priority | **P2:** remove the helper in an isolated decluttering change. |
| Acceptance / verification | Repository search finds no remaining reference; module import and retained v1 tutorial smoke test pass. |
| Dependencies / risks | Low risk; recheck dynamic/notebook references at the implementation revision. Execution not authorized. |

### `LOAD-D06` - Remove duplicate and unused imports

| Field | Plan |
|---|---|
| Linked candidate | `LOAD-D06` |
| Current / expected | Duplicate `numpy`/`simple_colors` imports and unused imported names add no behavior. Expected state has one required import per dependency. |
| Affected scope | Import block in `src/Functions_Load_Emulator_and_DSM.py` |
| Recommended action / priority | **P2:** remove only imports proven unused after the DSM removal decision is applied. |
| Acceptance / verification | Static unused-import check and LOAD module import pass; retained v1 behavior is unchanged under `LOAD-T18`. |
| Dependencies / risks | Perform after or with `LOAD-D01`, because DSM removal changes the necessary import set. Execution not authorized. |

### `LOAD-D07` - Remove obsolete v2 input workbook tree

| Field | Plan |
|---|---|
| Linked candidate / requirement | `LOAD-D07`; retained v1 is the only supported emulator |
| Current / expected | Unreferenced `input_emulator_v2` files remain tracked. Expected state contains only retained v1 inputs and no v2 configuration/documentation references. |
| Affected scope | `files/energy/input/load_emulator/input_emulator_v2/` and any stale references found at implementation time |
| Recommended action / priority | **P2:** remove the obsolete tree after one final external-data-contract confirmation. |
| Acceptance / verification | Repository search finds no v2 reference; v1 module import and `LOAD-T13` pass without configuration changes. |
| Dependencies / risks | Confirm no external delivery contract depends on repository storage of the files. Do not recreate or redirect v2 code paths. Execution not authorized. |

### `LOAD-D08` - Remove tracked DSM optimizer bytecode

| Field | Plan |
|---|---|
| Linked candidates | `LOAD-D08`, `LOAD-D01` |
| Current / expected | Tracked `__pycache__/*.pyc` artifacts remain under the optimizer. Generated bytecode must not be versioned. |
| Affected scope | `files/energy/input/DSM_optimizer/**/__pycache__/` and ignore policy if required |
| Recommended action / priority | **P2:** remove with `LOAD-D01`; otherwise remove bytecode alone and prevent re-addition. |
| Acceptance / verification | `git ls-files` reports no tracked optimizer bytecode; retained LOAD import passes. |
| Dependencies / risks | If `LOAD-D01` removes the package, this action is subsumed. Avoid deleting unrelated caches outside the named scope. Execution not authorized. |

### `LOAD-D09` - Remove unconsumed household-heterogeneity sheets

| Field | Plan |
|---|---|
| Linked requirement / finding | `LOAD-REQ-21`, `LOAD-F09` |
| Current / expected | `appliance_owner`, `appliance_availability`, `family_types`, and `week_usage_probability_1` are unconsumed. Retained v1 remains one fully equipped household archetype. |
| Affected scope | `appliance_usage_probability_v1.xlsx` and authoritative provenance documentation |
| Recommended action / priority | **P2:** first preserve any unique source/provenance information, then remove only the four unconsumed sheets. |
| Acceptance / verification | Required retained sheets load; seeded ordinary emulation remains numerically unchanged for the same seed; provenance records identify any preserved source information; `LOAD-T18` passes. |
| Dependencies / risks | Blocked by completion of the relevant `LOAD-B08` provenance capture. Workbook edits risk formatting or sheet-name damage; verify by programmatic read and runtime scenario. Execution not authorized. |

## 2. Debugging and documentation backlog

### `LOAD-B01` - Add controlled stochastic seeding

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F05`, `LOAD-REQ-02` |
| Current / expected | Python and NumPy random sources are uncontrolled. Expected behavior supports a documented seed propagated to all LOAD randomness without changing distributions; any unseeded mode must be explicit. |
| Affected scope | LOAD wrapper and `create_appliance_start_time()`; provider random variation in `src/Functions_General.py`; configuration/documentation |
| Recommended action / priority | **P1:** introduce one scenario seed contract and initialize or inject both random sources at the defined boundary. |
| Acceptance / verification | `LOAD-T10`: identical inputs and seed produce byte-for-byte-equivalent numeric profiles and timestamps; a different seed changes stochastic output; replay mode remains independent and supported. |
| Dependencies / risks | Do not reseed inside per-user/appliance loops or accidentally correlate streams. Define compatibility for callers that omit the seed. Approval required. |

### `LOAD-B02` - Correct hourly shared-calendar construction

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F01`, `LOAD-REQ-03` |
| Current / expected | `generate_calendar()` repeats 96-value tariff vectors for hourly calendars and fails before LOAD. Expected hourly calendar has 8,760 ordered 2026 timestamps and one valid tariff band per row; 15-minute output remains 35,040 rows. |
| Affected scope | `src/Functions_General.py:126-250`; `INT-01`; downstream LOAD/ENERGY verification |
| Recommended action / priority | **P0:** make tariff assignment derive from actual timestamp/day semantics rather than fixed samples-per-day assumptions. |
| Acceptance / verification | Rerun `LOAD-RUN-01`; validate exact hourly and 15-minute calendar shapes, timestamp uniqueness/order, day-type and tariff assignments; then execute `LOAD-B04`/`LOAD-T12`. |
| Dependencies / risks | Shared GEN change can affect every section. Require GEN/LOAD/ENERGY review and preserve 15-minute baseline hashes or accepted equivalence. Approval required. |

### `LOAD-B03` - Define and validate the real-profile input contract

| Field | Plan |
|---|---|
| Linked finding | `LOAD-F02` |
| Current / expected | `filename_load` is required in code but absent from committed configuration. Expected state has an explicit path and validates existence, datetime index, user columns, timestep, coverage, units, NaNs, and missing timestamps before assembly. |
| Affected scope | `config.yml`; `load_profile_all_users()` and `load_profile_single_user()`; user-facing documentation |
| Recommended action / priority | **P1:** add the configuration contract and reuse the common completeness validation from `LOAD-B05`. |
| Acceptance / verification | Valid committed fixture completes the provider scenario without temporary injection; absent file/key, wrong columns, NaN, and missing timestamps fail before assembly with actionable messages; `LOAD-T13` passes. |
| Dependencies / risks | Coordinate with `LOAD-B05` to avoid duplicate validators. Do not claim the structural fixture as authoritative provenance (`LOAD-F09`). Approval required. |

### `LOAD-B04` - Implement hourly timestep-energy aggregation

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F01`, `LOAD-REQ-10`, `LOAD-REQ-11`, `LOAD-REQ-17` |
| Current / expected | Retained v1 constructs fixed 96-slot quarter-hour profiles. Expected hourly LOAD is the sum of each ordered group of four quarter-hourly energy values, never an average or power conversion. |
| Affected scope | LOAD emulator calendar/output construction, provider normalization, and `INT-02` LOAD-to-ENERGY handoff |
| Recommended action / priority | **P0 after `LOAD-B02`:** retain the quarter-hour appliance model and add explicit complete-hour energy aggregation at the defined output boundary. |
| Acceptance / verification | `LOAD-T12`: every hourly value equals four quarter-hours within documented floating-point tolerance; annual output has 8,760 complete timestamps; ENERGY consumes hourly kWh without rescaling; existing `LOAD-T14`–`LOAD-T16` remain valid at 15 minutes. |
| Dependencies / risks | Depends on `LOAD-B02`; joint LOAD/ENERGY interface review required. Reject incomplete hours rather than silently filling them. Approval required. |

### `LOAD-B05` - Enforce complete-input and missing-data policy

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F06`, `LOAD-REQ-06`, `LOAD-REQ-12` |
| Current / expected | A late generic NaN assertion does not validate absent timestamps or provide required guidance. Expected behavior accepts valid zeros and rejects NaNs, duplicates, and missing expected timestamps before consumption, identifying the input and directing external preprocessing. |
| Affected scope | All `LOAD-M02` providers and persisted emulated input; shared validation helper if introduced |
| Recommended action / priority | **P0:** validate expected index, uniqueness, coverage, required columns, numeric values, and NaNs before row alignment or merge. |
| Acceptance / verification | `LOAD-T11` passes for every provider: complete zero profile accepted; one NaN, duplicate, or removed timestamp rejected; message identifies the source and instructs the user to supply externally completed data; no imputation or zero fill. |
| Dependencies / risks | Coordinate with `LOAD-B03`; preserve legitimate zero values and avoid broad exception handling. Approval required. |

### `LOAD-B06` - Correct third-use placement

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F04`, `LOAD-REQ-13` |
| Current / expected | Third-use branch checks `start_time_3` but places the cycle at `start_time_2`. Expected behavior passes the third start and preserves independent spillover state. |
| Affected scope | `create_single_user_load_profile()` in `src/Functions_Load_Emulator_and_DSM.py` |
| Recommended action / priority | **P1:** replace the incorrect argument only; do not alter sampling or profile arithmetic. |
| Acceptance / verification | `LOAD-T09` with starts 10/30/60 shows exactly one correctly shaped cycle at each start and correct next-day spillover; `LOAD-T01` remains passing. |
| Dependencies / risks | Total-energy assertions alone are insufficient. Keep the change separate from language cleanup. Approval required. |

### `LOAD-B07` - Apply weekday activation probabilities to both flexible appliances

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F08`, `LOAD-REQ-22` |
| Current / expected | Default execution bypasses weekday activation, and the optional branch reads only washing-machine probabilities. Expected behavior uses existing day-category probabilities for washing machines and dishwashers while preserving accepted independent sampling and one-to-three-use distributions. |
| Affected scope | `create_appliance_start_time()` and wrapper activation semantics; usage-probability workbook |
| Recommended action / priority | **P1:** make the intended probabilistic activation path explicit for both flexible appliances; do not introduce occupancy, correlation, seasonality, or heterogeneity. |
| Acceptance / verification | `LOAD-T17`: controlled draws activate/deactivate each flexible appliance according to Working-day/Saturday/Sunday weights; inactive days have no cycle; active days preserve use-count sampling. |
| Dependencies / risks | Coordinate deterministic testing with `LOAD-B01`. Avoid changing other appliances or reduced-appliance/replay modes. Approval required. |

### `LOAD-B08` - Complete LOAD source-provenance documentation

| Field | Plan |
|---|---|
| Linked finding / requirements | `LOAD-F09`, `LOAD-REQ-18`, `LOAD-REQ-20` |
| Current / expected | Source documentation exists outside the current audit evidence, and the prior research-centre paper is not mapped to individual inputs. Expected documentation distinguishes original source, repository location, consumed quantity, transformation, and unresolved origin for every retained input. |
| Affected scope | LOAD Input Data Register and authoritative provider/v1 documentation; no scientific values changed |
| Recommended action / priority | **P2:** obtain the source materials, record exact citations and field/sheet mappings, and explicitly leave unmatched quantities unknown. |
| Acceptance / verification | Every retained `LOAD-IN-01`–`LOAD-IN-07` entry links to supplied evidence or states unresolved provenance; no potential reference is presented as historical origin. |
| Dependencies / risks | Required before `LOAD-D09` and overall audit closure. Documentation must not overwrite the independently verified current requirements. Approval required for scientific attribution. |

### `LOAD-B09` - Document annual-only boundary applicability

| Field | Plan |
|---|---|
| Linked finding / requirement | `LOAD-F10`, `LOAD-REQ-24` |
| Current / expected | External simulation-window carry-in/carry-out is omitted. Expected documentation states that this approximation is accepted only for the annual reference baseline and that short-window runs are unvalidated. |
| Affected scope | User/model documentation and testing scope; no code change |
| Recommended action / priority | **P2:** preserve the limitation and add a scope warning where simulation duration is documented. |
| Acceptance / verification | Documentation states the annual-only acceptance and does not claim exact boundary conservation; short-window support remains excluded unless separately approved. |
| Dependencies / risks | Do not turn the accepted limitation into an unapproved model change. |

## 3. English-standardization backlog

Language work must be behavior-preserving and should not be combined with
scientific fixes where practical.

### `LOAD-L01` - Standardize LOAD-owned identifiers and text

| Field | Plan |
|---|---|
| Linked requirement | Step 8 repository English-standardization requirement; affected findings `LOAD-F04`, `LOAD-F05`, and `LOAD-F08` identify nearby code but are not caused by language |
| Current / expected | The LOAD module contains the Italian parameter `calendario`, mixed/incorrect English docstrings and comments, and non-actionable assertion text such as `"The timesteps are equal!"`. Expected state uses technically accurate English without changing behavior. |
| Affected scope | `src/Functions_Load_Emulator_and_DSM.py`, especially start-time/calendar functions and user-facing errors |
| Recommended action / priority | **P2:** rename internal identifiers such as `calendario` to `calendar_df`; correct docstrings/comments/messages; preserve public/configuration/serialized names unless a migration is explicitly approved. |
| Acceptance / verification | All in-repository call sites are updated; import and behavior tests pass; serialized dictionary keys, workbook sheet names, and configuration keys remain compatible; `LOAD-T19` confirms unchanged outputs for a fixed seed. |
| Dependencies / risks | Execute separately from `LOAD-B06`/`LOAD-B07` where possible. Search notebooks and external-facing signatures before renaming. Not a functional defect. |

### `LOAD-L02` - Standardize shared GEN calendar/provider identifiers and messages

| Field | Plan |
|---|---|
| Linked findings | `LOAD-F01`, `LOAD-F02`, `LOAD-F06`; language itself is not the defect |
| Current / expected | Relevant shared paths use Italian identifiers such as `filename_giorni_tipo`, `giorni_tipo`, and abbreviated weekday arrays, plus mixed-language comments and assertion/print messages. Expected state is clear English with actionable exceptions. |
| Affected scope | Relevant calendar and LOAD-provider portions of `src/Functions_General.py`; configuration compatibility boundary |
| Recommended action / priority | **P2 after functional corrections:** translate internal identifiers/comments and replace affected user messages with clear English. Keep existing configuration keys and source column labels unless a separately approved migration includes compatibility handling. |
| Acceptance / verification | `LOAD-T12`, `LOAD-T13`, and `LOAD-T19` pass; no config/workbook schema is silently renamed; error messages retain the requirements from `LOAD-B03`/`LOAD-B05`. |
| Dependencies / risks | Shared GEN ownership; renaming configuration keys or workbook columns can break other sections and requires cross-section approval. |

## 4. Testing plan

| Test ID | Type | Linked findings/actions | Independent acceptance criterion | Execution phase / dependency |
|---|---|---|---|---|
| `LOAD-T09` | Functional / boundary | `LOAD-F04`, `LOAD-B06` | Starts 10/30/60 create one correctly shaped cycle at each start with independent spillover. | Debugging verification after `LOAD-B06` |
| `LOAD-T10` | Stochastic / regression | `LOAD-F05`, `LOAD-B01` | Same seed and inputs produce identical outputs; different seed changes stochastic results without schema changes. | After `LOAD-B01` |
| `LOAD-T11` | Data processing / negative cases | `LOAD-F06`, `LOAD-B03`, `LOAD-B05` | Valid zeros pass; NaN, duplicate, missing timestamp, wrong coverage, or missing user column fail before consumption with actionable guidance. | After common validation is implemented |
| `LOAD-T12` | Mathematical / integration / boundary | `LOAD-F01`, `LOAD-B02`, `LOAD-B04` | 8,760 hourly values equal four-quarter-hour sums within tolerance; timestamps are complete and ENERGY performs no rescaling. | After `LOAD-B02` then `LOAD-B04`; joint review |
| `LOAD-T13` | Integration / regression | `LOAD-F02`, `LOAD-F03`, `LOAD-F06`; provider and scenario preservation | ARERA, real, workbook, emulated, replay, and reduced-appliance scenarios produce complete aligned schemas with no silent repair. | After configuration/validation corrections and relevant decluttering |
| `LOAD-T17` | Scientific / stochastic | `LOAD-F08`, `LOAD-B07` | Controlled draws reproduce each flexible appliance's day-category activation decision and retain accepted use-count sampling. | After `LOAD-B07`; deterministic control from `LOAD-B01` or isolated RNG fixture |
| `LOAD-T18` | Decluttering regression | `LOAD-D01`, `LOAD-D05`–`LOAD-D09` | Retained module imports, ordinary v1 scenarios execute, required workbook sheets load, and no removed dependency/reference remains. | After each coherent decluttering batch |
| `LOAD-T19` | Language parity | `LOAD-L01`, `LOAD-L02` | For fixed inputs and seed, numeric outputs and schemas are unchanged; only approved messages/names differ. | After each language-only change |
| `LOAD-T20` | Replay compatibility | `LOAD-D01`, `LOAD-B01`, `LOAD-REQ-08` | A valid ordinary start-time dictionary replays successfully; incompatible users/calendar/timestep fail explicitly rather than producing misaligned output. | Debugging/testing after DSM removal and seed contract |

## 5. Sequencing and approval decisions

Recommended dependency order:

1. Approve scope separately for decluttering, debugging, and language work.
2. Capture provenance needed by `LOAD-B08` before `LOAD-D09`.
3. Apply `LOAD-D01` with `LOAD-D08`, then `LOAD-D06`; validate retained v1.
4. Implement `LOAD-B02` before `LOAD-B04`.
5. Coordinate `LOAD-B03` with common validation in `LOAD-B05`.
6. Implement `LOAD-B01` before full stochastic regression of `LOAD-B07`.
7. Apply `LOAD-B06` and `LOAD-B07` as separate scientific corrections.
8. Perform language-only work separately, after nearby functional corrections,
   and verify behavior parity.
9. Run the complete `LOAD-T09`–`LOAD-T20` plan before closing the later
   Debugging/Testing phases.

Required human decisions before execution:

- authorize each later phase and its included action IDs;
- confirm the shared GEN/LOAD/ENERGY ownership and acceptance tolerance for
  hourly work;
- approve the seed contract and whether unseeded execution remains supported;
- provide and approve provenance attribution;
- approve any compatibility migration for public signatures, configuration
  keys, workbook schemas, or persisted dictionaries.

## 6. Step 8 checklist status

| Step 8 check | Status | Evidence / limitation |
|---|---|---|
| Recommend removal, preservation, suspension, or investigation with dependencies and risks | `PASS` | `LOAD-D01`, `LOAD-D05`–`LOAD-D09`; replay/reduced-appliance paths are explicitly preserved. |
| Define confirmed scientific and functional corrections and intended behavior | `PASS` | `LOAD-B01`–`LOAD-B07` link every confirmed defect/discrepancy to acceptance criteria. |
| Identify English-standardization candidates and affected compatibility boundaries | `PASS` | `LOAD-L01`/`LOAD-L02` cover LOAD-owned and shared GEN paths, with public/config/workbook/serialization risks explicit. |
| Keep language-only changes distinct from scientific corrections | `PASS` | Separate backlog and parity test `LOAD-T19`; sequencing discourages mixed changes. |
| Define mathematical, data, boundary, integration, regression, and stochastic tests | `PASS` | `LOAD-T09`–`LOAD-T20` cover all applicable categories. |
| Specify finding, current/expected behavior, affected code, action, acceptance, verification, dependencies, and risks | `PASS` | Each backlog record contains the required fields. |
| Assign action/test IDs, priorities, decisions, and approval status | `PASS` | Stable IDs, P0–P2 priorities, dependency order, and explicit non-approval are recorded. |

## 7. Step 8 exit-gate assessment

**Confirmed Step 8 gate: COMPLETE.** The LOAD decluttering, debugging,
documentation, English-standardization, and testing recommendations are
evidence-linked and executable, with current and expected behavior, acceptance
criteria, dependencies, risks, ownership boundaries, and approval decisions
recorded. Accepted limitations and preserved scenario alternatives are not
misrepresented as defects or removal candidates.

Giulia Giacomini reviewed and confirmed this gate on 2026-12-22. Any later
Decluttering, Debugging, or Testing action IDs still require separate
authorization. Completing Step 8 does not modify code, approve an intervention,
or automatically advance to centralized Steps 9–10.

# LOAD Scientific Model Specification

| Field | Value |
|---|---|
| Section / scope | `LOAD` - retained v1 appliance-level demand emulation, provider assembly, and DSM alternatives |
| Audit step(s) | Step 4: Scientific and Mathematical Model Reconstruction |
| Owner / reviewer | Giulia Giacomini; reconstruction reviewed and Step-4 gate confirmed on 2026-12-22 |
| Source baseline | Git commit `5518df0df81d1c0c2a34aba17e1b2bd9d95a2960`; worktree was clean when inspected |
| Environment | Windows; approved `.venv` Python 3.11.9 baseline; `config.yml`; retained v1 workbooks and provider inputs |
| Artifact status | Reviewed by Giulia Giacomini on 2026-12-22; unknown/partial provenance accepted as a non-blocking limitation |
| Last updated | 2026-12-22 |

This artifact reconstructs what the current code calculates. It does not certify the
scientific adequacy or provenance of the workbook probabilities and appliance values,
or implementation compliance with the confirmed LOAD-to-ENERGY requirements.
Execution-flow and function inventory details remain
in the [LOAD functional map](functional-map.md).

## 1. Model inventory and boundaries

| ID | Model | Purpose | Main implementation |
|---|---|---|---|
| `LOAD-M01` | Stochastic appliance-profile aggregation | Generate a daily and annual demand profile for each emulated user from seven v1 appliance profiles and sampled start times | `create_appliance_start_time()`, `add_appliance()`, `create_single_user_load_profile()`, `create_single_user_load_profile_df()` in `src/Functions_Load_Emulator_and_DSM.py` |
| `LOAD-M02` | Provider normalization and user-profile assembly | Select ARERA, real, emulated, or workbook profiles and align them to the shared calendar | `load_profile_single_user()` and `load_profile_all_users()` in `src/Functions_General.py` |
| `LOAD-M03` | Simple DSM scheduling alternative | Replace selected flexible-appliance start times with samples from DSM probability tables | `create_all_user_appliance_DSM_start_time()` and `DSM_load_profile_emulator()` in `src/Functions_Load_Emulator_and_DSM.py` |

`LOAD-M01` and `LOAD-M03` are fixed at 96 quarter-hour slots per day. The
approved reference scenario uses `delta_t: "15Min"`. Under `LOAD-REQ-10`, all
LOAD values passed to `CACER_energy_flows()` must be energy per timestep:
`kWh/15min` at quarter-hourly resolution and `kWh` at hourly resolution, never
power. Implementation compliance and centralized reconciliation of `INT-02`
remain for later verification.

The LOAD section produces demand profiles; it does not calculate PV generation,
net energy balance, HVAC demand, grid conversion, tariffs, or reporting.

## 2. `LOAD-M01`: stochastic appliance-profile aggregation

### 2.1 Inputs and index sets

For each emulated user $u$, day $d \in \{0,\ldots,D-1\}$, appliance
$a \in A$, and quarter-hour slot $t \in \{0,\ldots,95\}$:

- $A =$ `electricity_mains`, `fridge`, `washing_machine`, `dish_washer`,
  `microwaves`, `tv`, and `oven` when `flag_all_appliance=True`.
- When `flag_all_appliance=False`, the flexible `washing_machine` and
  `dish_washer` are excluded from the aggregation, while their start-time
  dictionaries may still be generated.
- $p_{a,t}$ is the workbook value at row $t$ in
  `appliance_load_profile_v1.xlsx`, sheet `load_profile`.
- $q_{a,t}$ is the corresponding ordinary usage probability from
  `appliance_usage_probability_v1.xlsx`, sheet `daily_usage_probability`.
- $r_{a,n}$ is the probability of $n\in\{1,2,3\}$ daily uses from
  `num_of_uses`.

The v1 workbook has 96 rows and seven appliance columns. The code treats each
row as one 15-minute position. The intended unit is `kWh/15min` under
`LOAD-REQ-10`; whether every workbook value complies with that contract has not
yet been independently verified.

### 2.2 Sampling formulation

For an activated appliance, the first start slot is sampled as:

$$
 S_{u,a,d,1} \sim \operatorname{Categorical}
 \left(\frac{q_{a,0}}{\sum_t q_{a,t}},\ldots,
 \frac{q_{a,95}}{\sum_t q_{a,t}}\right).
$$

If multi-use is enabled, the number of uses is sampled as:

$$
 N_{u,a,d} \sim \operatorname{Categorical}(r_{a,1},r_{a,2},r_{a,3}).
$$

For $n>1$, the code creates a masked probability vector by setting entries in
the inclusive range $S_{u,a,d,n-1}\pm L_a$ to zero, where
$L_a$ is the count of non-zero rows in the appliance profile. It then samples
the next start from the remaining weights. This is implemented by
`set_values_to_zero()` and `random.choices()` in
`create_appliance_start_time()`.

The `washing_machine` may additionally be activated or not according to its
weekday-category probability when `flag_daily_activation=False`. The calendar
category is `Working_day`, `Saturday`, or `Sunday`, with Italian holidays mapped
to `Sunday` by `generate_calendar_modified()`.

The implementation uses Python's `random` module and does not set a seed.
Therefore, a fixed input configuration does not imply reproducible sampled
profiles unless the caller establishes random state externally.

### 2.3 Profile placement and midnight spillover

Let $p_a[k]$ be the appliance profile and $s=S_{u,a,d,n}$. The code places
the part beginning at $s$ into day $d$, and carries the tail beyond the
day boundary into the next day:

$$
 x_{u,a,d,n,t} =
 \begin{cases}
 0, & t < s,\\
 p_a[t-s], & s \leq t < 96,
 \end{cases}
$$

with spillover

$$
 c_{u,a,d,n,t} =
 \begin{cases}
 p_a[96-s+t], & 0 \leq t < s,\\
 0, & s \leq t < 96.
 \end{cases}
$$

`add_appliance()` adds $x$ to the current day and the previous day's
spillover buffer $c_{d-1}$, then returns the current spillover buffer for the
next iteration. `create_single_user_load_profile()` sums all appliance/use
contributions:

$$
 L_{u,d,t} = \sum_{a\in A}\sum_{n=1}^{N_{u,a,d}}
 \left(x_{u,a,d,n,t}+c_{u,a,d-1,n,t}\right).
$$

The daily matrices are concatenated in day order by
`create_single_user_load_profile_df()`. The concatenated values receive the
calendar datetime index generated by `generate_calendar_modified()`, producing
the persisted emulated profile.

### 2.4 Equation-to-code mapping

| Mathematical element | Code mapping |
|---|---|
| $A$, $p_{a,t}$, $L_a$ | `create_appliance_start_time()` and `create_single_user_load_profile()` load `filename_appliances_load` |
| $q_{a,t}$, $r_{a,n}$ | `create_appliance_start_time()` loads the `daily_usage_probability` and `num_of_uses` sheets |
| $S_{u,a,d,n}$ | `random.choices()` assignments to `start_time_df_1/2/3` |
| Activation category | `wm_week_usage_probability_df` branch in `create_appliance_start_time()` |
| Masked multi-use sampling | `set_values_to_zero()` followed by the second/third `random.choices()` |
| $x$ and $c$ | `add_appliance()` using `head(96-start_time)`, `tail(start_time)`, and zero padding |
| $L_{u,d,t}$ | `create_single_user_load_profile()` and `create_all_user_load_profile()` |
| Datetime-indexed output | `create_single_user_load_profile_df()` and `to_csv()` |

### 2.5 Constraints and assumptions

Explicit or implementation-inferred assumptions are:

1. Every appliance profile and probability vector has exactly 96 quarter-hour
   positions.
2. The start-time index is an integer in `[0,95]`.
3. Profile values are additive and non-negative; zero is a valid profile value,
   not a missing-data marker.
4. An appliance's non-zero-row count is an adequate separation width for
   multi-use sampling.
5. Spillover is retained only through the sequential daily aggregation; no
   explicit end-of-simulation carry-out series is produced.
6. The sampled appliance schedule is independent across users and, apart from
   the masking within one appliance/day, across appliance instances.
7. Italian holidays are treated as Sundays for the calendar category.

Under `LOAD-REQ-10`, $p_{a,t}$ must represent `kWh/15min`, not kW. The tutorial
describes quarterly load profiles, but file-level compliance and scientific
provenance remain to be verified.

### 2.6 Intended, implemented, and reference formulations

| Perspective | Evidence and conclusion |
|---|---|
| Intended | The v1 tutorial describes quarterly appliance usage probabilities and load profiles and exposes ordinary, reduced-appliance, replay, and DSM alternatives. `LOAD-REQ-02`, `LOAD-REQ-06`, `LOAD-REQ-08`, and `LOAD-REQ-10`–`LOAD-REQ-13` additionally require seeded reproducibility, timestep-energy semantics, four-to-one hourly aggregation, explicit missing-data rejection, correct third-use placement, valid zero consumption, and preservation of supported alternatives. |
| Implemented | The code samples from workbook vectors, shifts fixed-length profiles over 96 slots with midnight carryover, sums appliances, flattens days, and writes a datetime-indexed CSV. It uses unseeded `random.choices()` and hard-codes 96 slots. |
| Reference formulation | No external scientific source or historical theoretical origin for the workbook profiles or probability distributions is documented in the repository. The tutorial and workbooks are repository evidence of intended data structure, not an independently verified theoretical reference. |

Two confirmed implementation requirements require later debugging and
verification:

- The third-use branch in `create_single_user_load_profile()` tests
  `start_time_3` but calls `add_appliance()` with `start_time_2`. The function
  documentation and three-use data structures require `start_time_3`.
  `LOAD-REQ-13` confirms this as an error for later debugging (`LOAD-B06`);
  subsequent audit steps must verify and classify its observed consequences.
- `generate_calendar_modified()` always uses `15Min`, while the shared
  configuration permits `1H`. The fixed 96-slot model and the hourly
  requirements (`LOAD-REQ-03`/`LOAD-REQ-11`) require each hourly kWh value to
  equal the sum of the corresponding four quarter-hourly energy values. The
  current implementation does not yet demonstrate that formulation
  (`LOAD-B04`).

## 3. `LOAD-M02`: provider normalization and assembly

For each consuming user type $u$, `load_profile_single_user()` first selects
one provider:

$$
 y_u(t) =
 \begin{cases}
 y^{\mathrm{ARERA}}_u(t), & \text{load profile id = arera},\\
 y^{\mathrm{real}}_u(t), & \text{load profile id = real profile},\\
 y^{\mathrm{emulated}}_u(t), & \text{load profile id = emulated profile},\\
 y^{\mathrm{workbook}}_u(t), & \text{otherwise}.
 \end{cases}
$$

For workbook providers, the code applies weekly and yearly correction factors
and, when configured, a pointwise random factor:

$$
 y^{\mathrm{adjusted}}_u(t)
 = y_u(t)\,w_u(t)\,v_u(t)\,[1+\rho_u(t)],
$$

where $w$ and $v$ are the weekly and yearly factors and
$\rho\in[-r/100,+r/100]$ is sampled uniformly for the configured
`rand_factor`. ARERA receives the same random-factor treatment; real and
emulated profiles do not. For ARERA, monthly/day-type/hour matching and
15-minute upsampling occur before the merge. The returned series is indexed by
`datetime`.

`load_profile_all_users()` builds the shared calendar, invokes this selection
for every consuming user type, asserts that the assembled series has no NaN
values, drops calendar helper columns, and writes `filename_carichi`.
`CACER_energy_flows()` later reads this file and uses the selected load value as
`Eut`. Under `LOAD-REQ-10`, that value is energy per timestep, never power. The
code does not independently validate the unit at this boundary.

### Provider assumptions and unresolved semantics

- ARERA source data are hourly and are upsampled to 15-minute values; the
  helper called by `load_profile_single_user()` must preserve the
  `LOAD-REQ-10` timestep-energy contract. Implementation compliance remains to
  be independently verified.
- Real and emulated providers are expected to already align row-for-row with
  the calendar. The code concatenates them by row after dropping their
  `datetime` column.
- Workbook providers are assumed to contain the expected time/day/week
  dimensions and to be available through `xlwings`.
- `LOAD-REQ-06`/`LOAD-REQ-12` require NaNs and absent expected timestamps to
  raise a clear error directing the user to complete or preprocess data outside
  the simulator. Zero remains valid. Current implementation coverage of absent
  timestamps and provider-specific validation remains to be verified
  (`LOAD-B05`).
- `LOAD-REQ-10` resolves the LOAD-side quantity as energy per timestep. ENERGY
  and GRID interpretation and implementation compliance still require joint
  interface review under `INT-02`.

## 4. `LOAD-M03`: simple DSM alternative

The simple DSM branch starts from the persisted ordinary start-time dictionaries.
For each DSM user and each flexible appliance
$a\in\{\mathrm{washing\_machine},\mathrm{dish\_washer}\}$, it resamples start
times using the `daily_usage_probability_DSM` sheet. Washing-machine activation
also uses the weekday-category probability. The resulting dictionaries are
passed through the same aggregation equations in `LOAD-M01` and are written to
`filename_DSM_emulated_load_profile`.

The optional optimized DSM path imports or creates optimized start-time
dictionaries through `ott_year()` and then uses the same profile aggregation.
The responsible researcher has classified DSM as outside the minimum baseline
(`LOAD-REQ-01` and `LOAD-REQ-07`) while retaining its code for later
decluttering analysis. This specification documents it as an alternative and
does not treat its presence as evidence that the baseline requires DSM.

## 5. Input Data Register

| ID | Original source / repository input | Consumed by | Physical quantity and unit | Resolution / coverage | Transformations and missing-data treatment | Suitability status |
|---|---|---|---|---|---|---|
| `LOAD-IN-01` | `files/energy/input/load_emulator/input_emulator_v1/appliance_load_profile_v1.xlsx`, `load_profile` | `LOAD-M01` | Intended appliance energy: `kWh/15min` (`LOAD-REQ-10`) | 96 rows per day; seven appliances; repeated across configured days | Shifted by sampled start time, padded, carried across midnight, summed | Structure verified; file compliance/provenance open |
| `LOAD-IN-02` | Same workbook, `appliance_usage_probability_v1.xlsx`, `daily_usage_probability` | `LOAD-M01` | Dimensionless start-time weights | 96 quarter-hour positions per appliance | Normalized implicitly by `random.choices()`; zero weights are retained | Structure verified; empirical provenance open |
| `LOAD-IN-03` | Same probability workbook, `num_of_uses`, `week_usage_probability` | `LOAD-M01` | Dimensionless categorical weights | 1–3 uses; weekday categories | Used for multi-use count and optional washing-machine activation | Structure verified; empirical provenance open |
| `LOAD-IN-04` | Same probability workbook, `daily_usage_probability_DSM` | `LOAD-M03` | Dimensionless DSM start-time weights | 96 quarter-hour positions | Replaces flexible-appliance start times for DSM users | Outside minimum baseline; provenance open |
| `LOAD-IN-05` | `files/energy/input/prelievo_orario_ARERA.csv` | `LOAD-M02` | Intended timestep energy: hourly `kWh`, quarter-hourly `kWh/15min` (`LOAD-REQ-10`) | Hourly, monthly, day-type dependent | Mapped to day type/hour; upsampled when `delta_t="15Min"` | Provider path verified; conversion compliance/provenance open |
| `LOAD-IN-06` | Configured real-profile CSV (`config.yml:filename_load`) | `LOAD-M02` | Intended timestep energy: `kWh/15min` or hourly `kWh` (`LOAD-REQ-10`) | Datetime-indexed; filtered to configured year for one-year runs | Row-aligned to shared calendar; no random factor | Provider path verified; source suitability/compliance open |
| `LOAD-IN-07` | `config.yml:filename_carico_input` workbook | `LOAD-M02` | Intended timestep energy: `kWh/15min` or hourly `kWh` (`LOAD-REQ-10`) | Time/day/week workbook tables | Weekly/yearly factors and optional random variation applied | Provider path verified; compliance/provenance open |
| `LOAD-IN-08` | `config.yml`, user registries, shared calendar | `LOAD-M01`/`LOAD-M02` | Scenario metadata and datetime convention | Configured lifetime and `delta_t` | Selects users/providers and supplies output datetime index | Configuration trace verified |

Zeros are valid load values under `LOAD-REQ-06`. NaN values and absent expected
timestamps are missing data; the current provider assembly assertion prevents
NaN values from reaching `carichi.csv`, but the approved scientific response to
missing data has not been defined.

## 6. Step-4 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Identify scientific calculations and contributing functions | `PASS` | `LOAD-M01`–`LOAD-M03`; source mappings above and [functional map](functional-map.md) |
| Reconstruct implemented equations and define variables, units, indices, and time conventions | `PASS` | Equations and indices are code-traceable; `LOAD-REQ-10`/`LOAD-REQ-11` define timestep-energy units and hourly aggregation. Implementation compliance remains for Step 6. |
| Identify numerical methods, initial/boundary conditions, stochastic formulations, and assumptions | `PASS` | Categorical sampling, 96-slot placement, midnight spillover, holiday mapping, and unseeded randomness documented above |
| Map equations and symbols to Python operations | `PASS` | Equation-to-code tables in Sections 2 and 3 |
| Explain physical meaning and intermediate calculations | `PASS` | Appliance placement, aggregation, provider corrections, and downstream handoff described |
| Review existing requirements and intended quantities/conditions | `PASS` | `LOAD-REQ-10`–`LOAD-REQ-13` resolve units, hourly aggregation, missing-data response, and third-use intent on 2026-12-22 |
| Classify theoretical sources and compare intended/implemented/reference formulations | `OPEN` | Exact provenance remains unresolved under `LOAD-REQ-14`; accepted as a recorded non-blocking Step-4 limitation under `LOAD-REQ-15` |
| Researcher review of reconstruction | `PASS` | Giulia Giacomini reviewed the reconstruction and confirmed the Step-4 gate on 2026-12-22 |

## 7. Requirement decisions, remaining question, and exit gate

| Question | Resolution |
|---|---|
| `LOAD-Q01` / `INT-02` | **Resolved by `LOAD-REQ-10`:** all quantities are energy per timestep, expressed as `kWh/15min` at quarter-hourly resolution or `kWh` at hourly resolution; never power. Implementation and cross-section verification remain later work. |
| `LOAD-Q02` / `LOAD-REQ-03` | **Resolved by `LOAD-REQ-11`:** each hourly kWh value is the sum of its four quarter-hourly energy values. Recorded as debugging handoff `LOAD-B04`. |
| `LOAD-Q03` / `LOAD-REQ-06` | **Resolved by `LOAD-REQ-12`:** NaNs and absent expected timestamps must raise an actionable error; users must complete/preprocess data outside the simulator. Recorded as `LOAD-B05`. |
| `LOAD-Q04` | **Resolved by `LOAD-REQ-13`:** the third-use mismatch is an error. Recorded as `LOAD-B06`; later audit steps must verify its consequences and intervention criteria. |
| `LOAD-Q05` | **OPEN, accepted non-blocking under `LOAD-REQ-14`/`LOAD-REQ-15`:** some inputs derive from a previous research-centre paper, but the paper is not yet identified and does not cover all inputs. Missing evidence: exact citation and mapping from each workbook quantity to its source. Impact: provenance and scientific adequacy cannot yet be confirmed; Step 4 may close conditionally while this is revisited later. Owner: responsible researcher. |

### Confirmed Step-4 gate status

**CONDITIONALLY COMPLETE (confirmed by Giulia Giacomini on 2026-12-22).** The relevant LOAD
scientific operations, equations, assumptions, inputs, code mappings, intended
units, hourly aggregation, missing-data behavior, and third-use intent are now
documented. `LOAD-Q01`–`LOAD-Q04` no longer block the reconstruction.

No further action is required to satisfy the confirmed Step-4 gate. Exact source
identification and input-to-source mapping for `LOAD-Q05` remain an explicitly
accepted non-blocking limitation and must be revisited during subsequent input
provenance and scientific-adequacy assessment.

Implementation compliance, runtime confirmation, defect classification, and
intervention approval belong to Steps 6–8 and do not need to be completed to
close Step 4. No source change, decluttering action, debugging correction, or
systematic test is authorized by this artifact.

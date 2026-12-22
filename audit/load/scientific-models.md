# LOAD Scientific Model Specification

| Field | Value |
|---|---|
| Section / scope | `LOAD` - retained v1 appliance-level demand emulation, provider assembly, and DSM alternatives |
| Audit step(s) | Steps 4–5: Scientific and Mathematical Model Reconstruction; Scientific Model and Input Data Assessment |
| Owner / reviewer | Giulia Giacomini; reconstruction reviewed and Step-4 gate confirmed on 2026-12-22 |
| Source baseline | Git commit `9a5274242f6ede8603831f8c4e14a674f06f137d`; worktree was clean before the Step-5 artifact update |
| Environment | Windows; approved `.venv` Python 3.11.9 baseline; `config.yml`; retained v1 workbooks and provider inputs |
| Artifact status | Reviewed; Step 4 confirmed `CONDITIONALLY COMPLETE` and Step 5 confirmed `COMPLETE` by Giulia Giacomini on 2026-12-22 |
| Last updated | 2026-12-22 |

This artifact reconstructs what the current code calculates and records the
Step-5 scientific-adequacy assessment. Scientific acceptance is distinct from
implementation compliance with the confirmed LOAD-to-ENERGY requirements.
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

## 5. Step-5 scientific adequacy and provenance assessment

### 5.1 Adequacy checks

The assessment is limited to evidence available in the repository and the
approved LOAD requirements. It evaluates whether the inputs are structurally
and scientifically suitable for the intended one-year demand-profile use; it
does not certify historical provenance or replace the later implementation and
interface verification steps.

| Topic | Evidence and assessment | Status |
|---|---|---|
| Physical meaning and dimensional consistency | `LOAD-REQ-10` defines timestep energy (`kWh/15min` at 15-minute resolution and `kWh` at hourly resolution). The responsible researcher has confirmed the v1 values and provider semantics as the authoritative scientific source under `LOAD-REQ-16`/`LOAD-REQ-17`. Reassessment is required only if simulation evidence reveals an inconsistency. | `PASS` |
| Appliance-profile numerical quality | The Step-5 diagnostic found 96x7 v1 profiles, zero NaNs, zero negative values, and non-zero support consistent with the seven appliance columns. The responsible researcher accepts their calibration for the intended reference application under `LOAD-REQ-16`. | `PASS` |
| Usage-probability inputs | `daily_usage_probability` and `daily_usage_probability_DSM` are 96x7, `num_of_uses` is 3x7, and `week_usage_probability` is 5x3; all contain finite values in the observed ranges. `LOAD-REQ-23` accepts the fixed distributions and one-to-three-use cap for retained v1 unless simulation evidence reveals an inconsistency. | `PASS` |
| Temporal assumptions | The v1 model fixes 96 quarter-hour positions, repeats the profile over configured days, carries appliance tails across midnight, and maps Italian holidays to `Sunday`. `LOAD-REQ-17` confirms the 15-minute and hourly scientific semantics. The actual hourly calendar failure remains an implementation inconsistency under `LOAD-B02`/`LOAD-B04`, not an open scientific requirement. | `PASS` for scientific requirement; implementation issue retained |
| Provider coverage and suitability | ARERA has 79,344 finite rows covering all 12 months, three day types, five power classes, and 24 hours without duplicate composite keys. The workbook provider exposes 15-minute tables and yearly corrections. The responsible researcher confirms that original-source documentation exists and will be supplied by the end of debugging (`LOAD-REQ-18`). | `PASS`; documentation follow-up recorded |
| Missing-data semantics | Preserved 15-minute generated outputs and `carichi.csv` contain no NaNs or negative numeric values. `LOAD-REQ-12` defines the required actionable rejection policy, and `LOAD-REQ-19` confirms that implementation belongs to debugging under `LOAD-B05`. | `PASS` for policy; implementation pending |
| Population and scenario representativeness | The retained v1 execution uses a common fixed set of appliance profiles and probability tables for every emulated user. `LOAD-REQ-21` defines this intentionally as one fully equipped household archetype and classifies the unconsumed ownership/family sheets as `LOAD-D09` for later removal after preserving required provenance. | `PASS` for the approved v1 scope |

### 5.2 Underlying model quality assessment

#### Strengths

1. **Transparent and interpretable construction.** The output is an explicit
   sum of named appliance profiles placed at sampled start times. Each generated
   contribution can be traced to a workbook profile, probability vector, and
   placement operation.
2. **Sub-hourly temporal detail.** The retained model operates at 15-minute
   resolution and represents appliance cycles rather than only annual or daily
   totals.
3. **Explicit midnight continuation.** Appliance cycles that start late in a
   day are carried into the following day, avoiding artificial truncation at
   every internal day boundary.
4. **Scenario alternatives.** Replay of persisted schedules, reduced-appliance
   execution, multi-use control, and provider selection support reproducible or
   comparative scenarios once the seed and validation issues are addressed.
5. **Provider interoperability.** Emulated, ARERA, real-profile, and workbook
   inputs are normalized into the same datetime-indexed LOAD-to-ENERGY
   interface.
6. **Human-confirmed physical contract.** Timestep-energy units and hourly
   aggregation are explicit under `LOAD-REQ-10`, `LOAD-REQ-11`,
   `LOAD-REQ-16`, and `LOAD-REQ-17`.

#### Weaknesses and applicability limits

1. **Homogeneous emulated households.** Every emulated user draws from the same
   seven appliance profiles and probability distributions. The registry selects
   whether a user is emulated, but it does not select household composition,
   occupancy, appliance ownership, or a family archetype.
2. **Single-archetype scope.** V1 deliberately represents one fully equipped
   household archetype. It is not a population-synthesis model.
   `flag_all_appliance=False` provides a coarse reduced-appliance alternative
   by removing `washing_machine` and `dish_washer` for every simulated user.
   The unused heterogeneity sheets are `LOAD-D09`.
3. **Limited activation modelling.** With the wrapper default
   `flag_daily_activation=True`, all appliances are activated each day and the
   weekday activation probabilities are bypassed. When the flag is false, only
   washing-machine activation uses `week_usage_probability`; the dishwasher
   row present in that sheet is not consumed. This may be a deliberate
   simplified scenario, but its scientific intent is not documented.
4. **Accepted behavioural simplification.** Start times are sampled
   independently across users and appliances except for within-appliance
   spacing. Occupancy, co-use, household routines, and event correlations are
   not represented. `LOAD-REQ-23` accepts this trade-off because those features
   would add substantial state and calibration complexity without a current
   baseline requirement.
5. **Accepted fixed distributions.** The same start-time distributions and the
   one-to-three-use cap apply throughout the year. `LOAD-REQ-23` accepts them
   unless simulation evidence shows a material inconsistency. The lower-cost
   improvement is `LOAD-B07`: use the existing day-category activation
   probabilities for the two flexible appliances.
6. **Annual boundary approximation.** Midnight spillover is propagated between
   simulated days, but there is no pre-simulation carry-in and the final day's
   carry-out is not emitted. `LOAD-REQ-24` accepts this as negligible for the
   annual reference baseline; short-window simulations remain unvalidated.
7. **Stochastic reproducibility is not controlled.** Python and NumPy random
   sources are unseeded (`LOAD-B01`).
8. **Known implementation limitations affect model realization.** The
   third-use placement error (`LOAD-B06`), hourly execution blockers
   (`LOAD-B02`/`LOAD-B04`), and pending missing-data validation (`LOAD-B05`)
   prevent the implementation from fully realizing all accepted requirements.

#### Evidence-linked areas for later improvement

| Area | Audit handoff |
|---|---|
| Preserve v1 as one fully equipped household archetype; remove unused household/family/ownership sheets after preserving required provenance information. | `LOAD-REQ-21`, `LOAD-D09` |
| Apply existing weekday activation probabilities to both washing machines and dishwashers; do not add occupancy, correlation, seasonality, or population synthesis. | `LOAD-REQ-22`, `LOAD-B07` |
| Preserve exact stochastic distributions while adding deterministic seed control. | `LOAD-B01` |
| Document annual-only validity of the boundary approximation; revisit exact conservation only if short-window support becomes a requirement. | Accepted limitation `LOAD-REQ-24`; no debugging action |
| Correct and verify hourly aggregation, third-use placement, and missing-data rejection. | `LOAD-B02`, `LOAD-B04`, `LOAD-B05`, `LOAD-B06` |
| Supply provider source documentation by the end of debugging and complete detailed v1 provenance mapping before the audit closes. | `LOAD-REQ-18`, `LOAD-REQ-20` |

### 5.3 Provenance and suitability conclusions

The repository location of each input is established. The responsible
researcher confirms that provider source documentation exists and will be
supplied by the end of debugging (`LOAD-REQ-18`). Detailed mapping from the v1
tables to their original sources remains on hold and must be revisited before
the end of the audit (`LOAD-REQ-20`). Neither item blocks Step 5.

The v1 inputs are suitable for the approved reference application:
dimensions, finite values, non-negative appliance values, required provider
coverage, units, and calibration are accepted under `LOAD-REQ-16` and
`LOAD-REQ-17`. The
workbook provider's raw worksheet contains formatting/header NaNs outside the
consumed table; this was checked and is not by itself evidence of missing
values in the parsed provider series. The committed configuration also has no
`filename_load` key, so the real-profile path cannot be selected reproducibly
without the temporary configuration change already recorded as `LOAD-F02`.

No new scientific discrepancy is confirmed by Step 5. Household composition
and appliance ownership are outside the retained fixed-archetype v1 scope, and
their unused workbook sheets are `LOAD-D09`. Provider documentation and
detailed provenance are scheduled follow-ups, while actual unit, hourly,
missing-data, or profile-calibration inconsistencies should be reopened only
when simulation or verification evidence demonstrates one.

## 6. Input Data Register

| ID | Original source / repository input | Consumed by | Physical quantity and unit | Resolution / coverage | Transformations and missing-data treatment | Suitability status |
|---|---|---|---|---|---|---|
| `LOAD-IN-01` | `files/energy/input/load_emulator/input_emulator_v1/appliance_load_profile_v1.xlsx`, `load_profile` | `LOAD-M01` | Appliance energy: `kWh/15min` (`LOAD-REQ-10`, `LOAD-REQ-16`) | 96 rows per day; seven appliances; repeated across configured days | Shifted by sampled start time, padded, carried across midnight, summed; diagnostic: 0 NaNs and 0 negative values | `PASS`; detailed provenance deferred by `LOAD-REQ-20` |
| `LOAD-IN-02` | Same workbook, `appliance_usage_probability_v1.xlsx`, `daily_usage_probability` | `LOAD-M01` | Dimensionless start-time weights | 96 quarter-hour positions per appliance | Normalized implicitly by `random.choices()`; zero weights are retained; diagnostic found finite 96x7 data | `PASS` for accepted fixed-archetype model; provenance deferred by `LOAD-REQ-20` |
| `LOAD-IN-03` | Same probability workbook, `num_of_uses`, `week_usage_probability` | `LOAD-M01` | Dimensionless categorical weights | 1–3 uses; weekday categories | Used for multi-use count and washing-machine activation; `LOAD-B07` extends the existing activation rule to dishwashers | `PASS`; accepted cap under `LOAD-REQ-23` |
| `LOAD-IN-04` | Same probability workbook, `daily_usage_probability_DSM` | `LOAD-M03` | Dimensionless DSM start-time weights | 96 quarter-hour positions | Replaces flexible-appliance start times for DSM users | Outside minimum baseline; provenance open |
| `LOAD-IN-05` | `files/energy/input/prelievo_orario_ARERA.csv` | `LOAD-M02` | Timestep energy: hourly `kWh`, quarter-hourly `kWh/15min` (`LOAD-REQ-10`, `LOAD-REQ-17`) | 79,344 rows; all months, three day types, five power classes, and 24 hours; no duplicate composite keys | Mapped to day type/hour; upsampled when `delta_t="15Min"` | `PASS`; source documentation due by end of debugging (`LOAD-REQ-18`) |
| `LOAD-IN-06` | Configured real-profile CSV (`config.yml:filename_load`) | `LOAD-M02` | Timestep energy: `kWh/15min` or hourly `kWh` (`LOAD-REQ-10`, `LOAD-REQ-17`) | Datetime-indexed; filtered to configured year for one-year runs | Row-aligned to shared calendar; no random factor; committed config does not define `filename_load` (`LOAD-F02`) | Scientific suitability accepted; reproducible configuration remains debugging candidate `LOAD-B03`; source documentation due under `LOAD-REQ-18` |
| `LOAD-IN-07` | `config.yml:filename_carico_input` workbook | `LOAD-M02` | Timestep energy: `kWh/15min` or hourly `kWh` (`LOAD-REQ-10`, `LOAD-REQ-17`) | 15-minute provider tables plus yearly correction sheet | Weekly/yearly factors and optional random variation applied; raw worksheet formatting NaNs are outside the parsed table | `PASS`; source documentation due by end of debugging (`LOAD-REQ-18`) |
| `LOAD-IN-08` | `config.yml`, user registries, shared calendar | `LOAD-M01`/`LOAD-M02` | Scenario metadata and datetime convention | Configured lifetime and `delta_t` | Selects users/providers and supplies output datetime index | Configuration trace verified |

Zeros are valid load values under `LOAD-REQ-06`. NaN values and absent expected
timestamps are missing data; the approved response is an actionable error
directing external completion/preprocessing under `LOAD-REQ-12`. The preserved
15-minute outputs contain no NaNs, but absent-timestamp and malformed-input
behavior remains unverified (`LOAD-B05`).

## 7. Step-4 checklist status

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

## 8. Step-4 requirement decisions, remaining question, and exit gate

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

## 9. Step-5 checklist status

| Check | Status | Evidence / limitation |
|---|---|---|
| Evaluate physical meaning, dimensional consistency, assumptions, simplifications, applicability, and numerical choices | `PASS` | Units, calibration, and temporal semantics are confirmed by the responsible researcher (`LOAD-REQ-16`/`LOAD-REQ-17`); strengths, weaknesses, limits, and improvement handoffs are assessed in Section 5.2. |
| Compare with available references and approved requirements | `PASS` | The responsible researcher is the authoritative source for current scientific acceptance. Provider documentation is due by the end of debugging (`LOAD-REQ-18`), and detailed provenance is deferred to before audit closure (`LOAD-REQ-20`). |
| Identify limitations and invalid scenarios | `PASS` | Section 5.2 records household homogeneity, activation simplifications, independence assumptions, fixed distributions, boundary treatment, and implementation limitations. Hourly scientific semantics are accepted; actual hourly execution remains blocked by recorded implementation issues. |
| Enrich the Input Data Register with provider/source, repository path, quantity, units, resolution, coverage, and preprocessing | `PASS` | Section 6 records all traceable repository inputs, transformations, observed coverage, and missing-data semantics. Original sources remain marked unknown rather than inferred. |
| Trace quantities from original data through loading/preprocessing to consumed values | `PASS` | Repository-to-consumer transformations and units are traceable. Original-document citations are scheduled under `LOAD-REQ-18`/`LOAD-REQ-20`, not treated as a Step-5 blocker. |
| Assess data quality, missing values, representativeness, and consistency with model assumptions | `PASS` | Available fixtures pass finite/non-negative and coverage checks; missing-data policy is accepted and deferred to debugging implementation. Household heterogeneity is an explicit model limitation and `LOAD-D09` decision, not an unrecorded uncertainty. |
| Flag unknown provenance or incompatible assumptions without inference | `PASS` | `LOAD-REQ-14` is recorded as partial, unresolved provenance; no undocumented paper attribution is made. |

## 10. Step-5 exit-gate assessment

**Status: COMPLETE — confirmed by responsible researcher Giulia Giacomini on
2026-12-22.** The updated scientific model specification and Input Data Register
assess adequacy and provenance to the extent repository evidence allows. The
Step-5 diagnostic used the approved `.venv` Python 3.11.9 environment and
`pandas`/`openpyxl` to inspect the inputs listed in Section 6 at revision
`9a5274242f6ede8603831f8c4e14a674f06f137d`. Its observed dimensions,
finite/non-negative checks, ARERA coverage, provider workbook coverage, and
preserved output shapes are recorded directly in Sections 5–6. A separate JSON
snapshot was intentionally removed as redundant: the reporting standard
requires traceable evidence, not a machine-readable duplicate.

Units, calibration, temporal semantics, provider suitability, missing-data
policy, fixed-archetype scope, behavioural simplifications, and annual boundary
treatment are accepted scientific decisions. Remaining work is explicitly
routed: implementation inconsistencies and flexible-appliance activation to
debugging, provider documentation to the end of debugging, detailed provenance
to before audit closure, and unused household/ownership sheets to `LOAD-D09`.
None is a Step-5 scientific-adequacy blocker.

The Step-5 gate, `LOAD-D09`, `LOAD-B07`, and the accepted simplifications are
confirmed by the responsible researcher. This confirmation closes Step 5 but
does not authorize a code change, execute decluttering/debugging, or
automatically authorize the next audit step.

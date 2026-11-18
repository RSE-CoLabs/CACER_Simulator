from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import math
import numbers
import random

import numpy as np
import pandas as pd


TIMESTEPS_PER_DAY = 96
V1_TIMESTEP = pd.Timedelta(minutes=15)
CROSS_DAY_SCHEDULING_POLICY = "allow_overlaps"
END_OF_SIMULATION_OVERFLOW_POLICY = "truncate"
SCHEDULED_APPLIANCES = (
    "electricity_mains",
    "fridge",
    "washing_machine",
    "dish_washer",
    "microwaves",
    "tv",
    "oven",
)
REDUCED_APPLIANCES = (
    "electricity_mains",
    "fridge",
    "microwaves",
    "tv",
    "oven",
)
SINGLE_USE_APPLIANCES = frozenset({"electricity_mains", "fridge"})

ScheduleUse = Mapping[str, pd.DataFrame]


class ScheduleValidationError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ScheduleContext:
    profile_type_id: str
    appliance: str
    day: int
    policy: str = "v1"


@dataclass(frozen=True, slots=True)
class SchedulingDiagnostic:
    profile_type_id: str
    day: int
    appliance: str
    requested_uses: int
    scheduled_uses: int
    reason: str | None


DiagnosticCallback = Callable[[SchedulingDiagnostic], None]


@dataclass(frozen=True, slots=True)
class V1Schedule:
    """Ordered start-time tables for every supported daily use."""

    uses: tuple[ScheduleUse, ...]

    def __post_init__(self) -> None:
        uses = tuple(self.uses)
        if not uses:
            raise ValueError("Emulator v1 schedules require at least one use mapping")
        for use_index, schedules in enumerate(uses, start=1):
            if not isinstance(schedules, Mapping):
                raise TypeError(
                    f"Schedule use {use_index} must be a mapping of "
                    "profile type IDs to DataFrames"
                )
            invalid_profile_type_ids = [
                profile_type_id
                for profile_type_id, schedule in schedules.items()
                if not isinstance(profile_type_id, str)
                or not isinstance(schedule, pd.DataFrame)
            ]
            if invalid_profile_type_ids:
                raise TypeError(
                    f"Schedule use {use_index} contains invalid entries for "
                    f"{invalid_profile_type_ids}"
                )
        object.__setattr__(self, "uses", uses)


@dataclass(frozen=True, slots=True)
class V1EmulatorInputs:
    """Validated in-memory workbook tables consumed by emulator v1."""

    appliance_profiles: pd.DataFrame
    daily_usage_probabilities: pd.DataFrame
    number_of_uses_probabilities: pd.DataFrame
    weekly_usage_probabilities: pd.DataFrame
    dsm_usage_probabilities: pd.DataFrame | None = None

    def __post_init__(self) -> None:
        required_tables = {
            "appliance_profiles": self.appliance_profiles,
            "daily_usage_probabilities": self.daily_usage_probabilities,
            "number_of_uses_probabilities": self.number_of_uses_probabilities,
            "weekly_usage_probabilities": self.weekly_usage_probabilities,
        }
        invalid_tables = [
            name
            for name, table in required_tables.items()
            if not isinstance(table, pd.DataFrame)
        ]
        if invalid_tables:
            raise TypeError(
                "Emulator v1 inputs must be pandas DataFrames: "
                f"{invalid_tables}"
            )
        if self.dsm_usage_probabilities is not None and not isinstance(
            self.dsm_usage_probabilities,
            pd.DataFrame,
        ):
            raise TypeError(
                "dsm_usage_probabilities must be a pandas DataFrame or None"
            )
        validate_v1_timestep_table(
            self.appliance_profiles,
            "appliance_profiles",
        )
        validate_v1_timestep_table(
            self.daily_usage_probabilities,
            "daily_usage_probabilities",
        )
        if self.dsm_usage_probabilities is not None:
            validate_v1_timestep_table(
                self.dsm_usage_probabilities,
                "dsm_usage_probabilities",
            )


@dataclass(frozen=True, slots=True)
class V1EmulatorOptions:
    """Scheduling policy with direct, identical normal and DSM semantics."""

    all_appliances: bool = True
    apply_daily_activation_probability: bool = True
    allow_multiple_daily_uses: bool = True


@dataclass(frozen=True, slots=True)
class V1EmulationResult:
    """Profiles and intermediate calculation data produced by emulator v1."""

    profiles: pd.DataFrame
    schedule: V1Schedule
    daily_profiles: Mapping[str, pd.DataFrame]

    def __post_init__(self) -> None:
        if not isinstance(self.profiles, pd.DataFrame):
            raise TypeError("profiles must be a pandas DataFrame")
        if not isinstance(self.schedule, V1Schedule):
            raise TypeError("schedule must be a V1Schedule")
        if not isinstance(self.daily_profiles, Mapping):
            raise TypeError(
                "daily_profiles must map profile type IDs to DataFrames"
            )
        invalid_profile_type_ids = [
            profile_type_id
            for profile_type_id, profile in self.daily_profiles.items()
            if not isinstance(profile_type_id, str)
            or not isinstance(profile, pd.DataFrame)
        ]
        if invalid_profile_type_ids:
            raise TypeError(
                "daily_profiles contains invalid entries for "
                f"{invalid_profile_type_ids}"
            )


def validate_v1_timestep_table(
    table: pd.DataFrame,
    table_name: str,
) -> None:
    """Require one quarter-hour value for every timestep in a day."""
    if len(table) != TIMESTEPS_PER_DAY:
        raise ValueError(
            f"Emulator v1 {table_name} must contain exactly "
            f"{TIMESTEPS_PER_DAY} quarter-hour timesteps"
        )


def create_start_time_frames(
    num_days: int,
    appliances: Sequence[str],
    supported_use_count: int,
) -> tuple[pd.DataFrame, ...]:
    if supported_use_count < 1:
        raise ScheduleValidationError(
            "At least one daily use must be supported"
        )
    return tuple(
        pd.DataFrame(index=np.arange(num_days), columns=appliances)
        for _ in range(supported_use_count)
    )


def select_daily_activation(
    probability_percent: float,
    *,
    rng: random.Random | None = None,
) -> bool:
    try:
        probability = float(probability_percent)
    except (TypeError, ValueError) as error:
        raise ScheduleValidationError(
            "Daily activation probability must be numeric"
        ) from error
    if not math.isfinite(probability) or not 0 <= probability <= 100:
        raise ScheduleValidationError(
            "Daily activation probability must be finite and between 0 and 100"
        )
    chooser = rng or random
    return chooser.choices(
        [True, False],
        weights=[probability, 100 - probability],
        k=1,
    )[0]


def select_number_of_uses(
    probabilities: Sequence[float],
    *,
    rng: random.Random | None = None,
) -> int:
    supported_counts = tuple(range(1, len(probabilities) + 1))
    _validate_probabilities(
        probabilities,
        expected_length=len(supported_counts),
        label="number-of-uses probabilities",
    )
    chooser = rng or random
    return chooser.choices(
        supported_counts,
        weights=probabilities,
        k=1,
    )[0]


def select_start_timestep(
    probabilities: Sequence[float],
    *,
    rng: random.Random | None = None,
) -> int:
    _validate_probabilities(
        probabilities,
        expected_length=TIMESTEPS_PER_DAY,
        label="start-time probabilities",
    )
    chooser = rng or random
    return chooser.choices(
        range(TIMESTEPS_PER_DAY),
        weights=probabilities,
        k=1,
    )[0]


def _exclude_cycle_window(
    probabilities: Sequence[float],
    selected_timestep: int,
    cycle_timesteps: int,
) -> list[float]:
    updated_probabilities = list(probabilities)
    start = max(0, selected_timestep - cycle_timesteps)
    end = min(
        len(updated_probabilities),
        selected_timestep + cycle_timesteps + 1,
    )
    for position in range(start, end):
        updated_probabilities[position] = 0
    return updated_probabilities


def has_available_start(probabilities: Sequence[float]) -> bool:
    return any(float(probability) > 0 for probability in probabilities)


def _validate_probabilities(
    probabilities: Sequence[float],
    *,
    expected_length: int,
    label: str,
) -> None:
    if len(probabilities) != expected_length:
        raise ScheduleValidationError(
            f"{label.capitalize()} must contain exactly "
            f"{expected_length} values"
        )
    try:
        numeric = np.asarray(probabilities, dtype=float)
    except (TypeError, ValueError) as error:
        raise ScheduleValidationError(
            f"{label.capitalize()} must be numeric"
        ) from error
    if numeric.ndim != 1:
        raise ScheduleValidationError(
            f"{label.capitalize()} must be a one-dimensional sequence"
        )
    if not np.isfinite(numeric).all():
        raise ScheduleValidationError(f"{label.capitalize()} must be finite")
    if (numeric < 0).any():
        raise ScheduleValidationError(
            f"{label.capitalize()} must be non-negative"
        )
    if not has_available_start(numeric):
        raise ScheduleValidationError(
            f"{label.capitalize()} must have a nonzero total probability"
        )


def validate_start_times(
    start_times: Sequence[int],
    minimum_separation: int,
    *,
    context: ScheduleContext,
) -> None:
    """Require in-range activations separated by strictly more than the cycle."""
    if minimum_separation < 0:
        raise ScheduleValidationError(
            "Minimum start-time separation must be non-negative"
        )
    for start_time in start_times:
        if (
            not isinstance(start_time, numbers.Integral)
            or isinstance(start_time, bool)
            or not 0 <= int(start_time) < TIMESTEPS_PER_DAY
        ):
            raise ScheduleValidationError(
                f"Invalid {context.policy} schedule for "
                f"{context.profile_type_id}, {context.appliance}, day "
                f"{context.day}: timestep {start_time!r} must be an integer "
                f"between 0 and {TIMESTEPS_PER_DAY - 1}"
            )
    for position, start_time in enumerate(start_times):
        for previous_start_time in start_times[:position]:
            separation = abs(start_time - previous_start_time)
            if separation <= minimum_separation:
                raise ScheduleValidationError(
                    f"Invalid {context.policy} schedule for "
                    f"{context.profile_type_id}, {context.appliance}, day "
                    f"{context.day}: start times {previous_start_time} and "
                    f"{start_time} are separated by {separation} timesteps; "
                    f"expected more than {minimum_separation}"
                )


def select_start_times(
    base_probabilities: Sequence[float],
    selected_number_of_uses: int,
    cycle_timesteps: int,
    *,
    context: ScheduleContext,
    rng: random.Random | None = None,
    initial_start_times: Sequence[int] = (),
) -> tuple[int, ...]:
    if selected_number_of_uses < 1:
        raise ScheduleValidationError(
            "Selected number of daily uses must be at least one"
        )
    _validate_probabilities(
        base_probabilities,
        expected_length=TIMESTEPS_PER_DAY,
        label="start-time probabilities",
    )
    selected_starts = list(initial_start_times)
    if len(selected_starts) > selected_number_of_uses:
        raise ScheduleValidationError(
            "Initial start times exceed the selected number of daily uses"
        )
    validate_start_times(
        selected_starts,
        cycle_timesteps,
        context=context,
    )
    for _ in range(len(selected_starts), selected_number_of_uses):
        available_probabilities = list(base_probabilities)
        for selected_start in selected_starts:
            available_probabilities = _exclude_cycle_window(
                available_probabilities,
                selected_start,
                cycle_timesteps,
            )
        start = select_start_timestep(available_probabilities, rng=rng)
        selected_starts.append(start)
        validate_start_times(
            selected_starts,
            cycle_timesteps,
            context=context,
        )
    return tuple(selected_starts)


def _build_profile_type_schedule(
    num_days: int,
    calendar: pd.DataFrame,
    options: V1EmulatorOptions,
    inputs: V1EmulatorInputs,
    *,
    profile_type_id: str = "<profile_type>",
    rng: random.Random | None = None,
    diagnostic_callback: DiagnosticCallback | None = None,
) -> tuple[pd.DataFrame, ...]:
    cycle_timesteps = (inputs.appliance_profiles != 0).sum()
    supported_use_count = len(inputs.number_of_uses_probabilities)
    washing_machine_weekly_probability = (
        inputs.weekly_usage_probabilities.loc["washing_machines"].copy()
    )
    use_frames = create_start_time_frames(
        num_days,
        SCHEDULED_APPLIANCES,
        supported_use_count,
    )

    for day in range(num_days):
        for appliance in SCHEDULED_APPLIANCES:
            is_active = True
            if (
                appliance == "washing_machine"
                and options.apply_daily_activation_probability
            ):
                day_type = calendar.iloc[day]["day_flag"]
                is_active = select_daily_activation(
                    washing_machine_weekly_probability[day_type],
                    rng=rng,
                )
            if not is_active:
                if diagnostic_callback is not None:
                    diagnostic_callback(
                        SchedulingDiagnostic(
                            profile_type_id=profile_type_id,
                            day=day,
                            appliance=appliance,
                            requested_uses=0,
                            scheduled_uses=0,
                            reason="daily_activation_probability",
                        )
                    )
                continue

            selected_uses = 1
            if options.allow_multiple_daily_uses:
                selected_uses = select_number_of_uses(
                    inputs.number_of_uses_probabilities[appliance].tolist(),
                    rng=rng,
                )

            selected_starts = select_start_times(
                inputs.daily_usage_probabilities[appliance].tolist(),
                selected_uses,
                int(cycle_timesteps[appliance]),
                context=ScheduleContext(
                    profile_type_id=profile_type_id,
                    appliance=appliance,
                    day=day,
                ),
                rng=rng,
            )
            for use_index, start in enumerate(selected_starts):
                use_frames[use_index].loc[day, appliance] = start
            if diagnostic_callback is not None:
                diagnostic_callback(
                    SchedulingDiagnostic(
                        profile_type_id=profile_type_id,
                        day=day,
                        appliance=appliance,
                        requested_uses=selected_uses,
                        scheduled_uses=len(selected_starts),
                        reason=None,
                    )
                )

    return use_frames


def build_schedule(
    profile_type_ids: Sequence[str],
    calendar: pd.DataFrame,
    inputs: V1EmulatorInputs,
    options: V1EmulatorOptions,
    *,
    rng: random.Random | None = None,
    diagnostic_callback: DiagnosticCallback | None = None,
) -> V1Schedule:
    num_days = validate_calendar(calendar)
    uses: list[dict[str, pd.DataFrame]] = [
        {} for _ in range(len(inputs.number_of_uses_probabilities))
    ]
    for profile_type_id in profile_type_ids:
        profile_schedule = _build_profile_type_schedule(
            num_days,
            calendar,
            options,
            inputs,
            profile_type_id=profile_type_id,
            rng=rng,
            diagnostic_callback=diagnostic_callback,
        )
        for use_index, schedule in enumerate(profile_schedule):
            uses[use_index][profile_type_id] = schedule
    return V1Schedule(tuple(uses))


def _overlay_appliance_cycle(
    daily_load: np.ndarray,
    appliance_cycle: np.ndarray,
    start_time: int,
    day: int,
) -> None:
    """Carry cycles across midnight and truncate after the final output day.

    Cross-day overlaps are intentionally allowed: a prior day's spill does not
    constrain independently sampled starts on the following day.
    """
    remaining = TIMESTEPS_PER_DAY - start_time
    daily_load[day, start_time:] += appliance_cycle[:remaining]
    overflow = appliance_cycle[remaining:]
    if overflow.size and day + 1 < len(daily_load):
        daily_load[day + 1, : overflow.size] += overflow


def _build_daily_profile_array(
    schedule: Sequence[pd.DataFrame],
    num_days: int,
    appliances: Sequence[str],
    appliance_cycles: Mapping[str, np.ndarray],
) -> np.ndarray:
    daily_load = np.zeros((num_days, TIMESTEPS_PER_DAY), dtype=float)
    for appliance in appliances:
        appliance_cycle = appliance_cycles[appliance]
        appliance_uses = (
            schedule[:1]
            if appliance in SINGLE_USE_APPLIANCES
            else schedule
        )
        for day in range(num_days):
            for use_frame in appliance_uses:
                timestep = use_frame[appliance].iat[day]
                if pd.isna(timestep):
                    continue
                _overlay_appliance_cycle(
                    daily_load,
                    appliance_cycle,
                    int(timestep),
                    day,
                )
    return daily_load


def _extract_appliance_cycles(
    appliance_profiles: pd.DataFrame,
    appliances: Sequence[str],
) -> dict[str, np.ndarray]:
    cycles = {
        appliance: appliance_profiles[appliance].to_numpy(dtype=float)
        for appliance in appliances
    }
    invalid_lengths = {
        appliance: len(cycle)
        for appliance, cycle in cycles.items()
        if len(cycle) != TIMESTEPS_PER_DAY
    }
    if invalid_lengths:
        raise ValueError(
            "Appliance cycles must contain exactly "
            f"{TIMESTEPS_PER_DAY} timesteps: {invalid_lengths}"
        )
    non_finite = [
        appliance
        for appliance, cycle in cycles.items()
        if not np.isfinite(cycle).all()
    ]
    if non_finite:
        raise ValueError(
            f"Appliance cycles must contain only finite values: {non_finite}"
        )
    return cycles


def build_daily_profiles_from_schedule(
    profile_type_ids: Sequence[str],
    schedule: V1Schedule,
    inputs: V1EmulatorInputs,
    options: V1EmulatorOptions,
    *,
    num_days: int,
) -> dict[str, pd.DataFrame]:
    appliances = (
        SCHEDULED_APPLIANCES
        if options.all_appliances
        else REDUCED_APPLIANCES
    )
    appliance_cycles = _extract_appliance_cycles(
        inputs.appliance_profiles,
        appliances,
    )
    return {
        profile_type_id: pd.DataFrame(
            _build_daily_profile_array(
            tuple(
                use[profile_type_id]
                for use in schedule.uses
            ),
            num_days,
            appliances,
            appliance_cycles,
            ).T
        )
        for profile_type_id in profile_type_ids
    }


def flatten_daily_profiles(
    daily_profiles: Mapping[str, pd.DataFrame],
    calendar: pd.DataFrame,
) -> pd.DataFrame:
    calendar_index = pd.DatetimeIndex(
        pd.to_datetime(calendar["datetime"].to_numpy(), errors="raise"),
        name="datetime",
    )
    flattened_profiles: dict[str, np.ndarray] = {}
    for profile_type_id, daily_profile in daily_profiles.items():
        flattened = daily_profile.to_numpy().reshape(-1, order="F")
        if len(flattened) != len(calendar_index):
            raise ValueError(
                f"Profile length for profile type {profile_type_id!r} "
                f"({len(flattened)}) does not match the calendar length "
                f"({len(calendar_index)})"
            )
        flattened_profiles[profile_type_id] = flattened
    return pd.DataFrame(flattened_profiles, index=calendar_index)


def emulate_load_profiles(
    profile_type_ids: Sequence[str],
    calendar: pd.DataFrame,
    inputs: V1EmulatorInputs,
    options: V1EmulatorOptions,
    *,
    schedule: V1Schedule | None = None,
    rng: random.Random | None = None,
    diagnostic_callback: DiagnosticCallback | None = None,
) -> V1EmulationResult:
    num_days = validate_calendar(calendar)
    selected_schedule = schedule or build_schedule(
        profile_type_ids,
        calendar,
        inputs,
        options,
        rng=rng,
        diagnostic_callback=diagnostic_callback,
    )
    daily_profiles = build_daily_profiles_from_schedule(
        profile_type_ids,
        selected_schedule,
        inputs,
        options,
        num_days=num_days,
    )
    profiles = flatten_daily_profiles(daily_profiles, calendar)
    return V1EmulationResult(
        profiles=profiles,
        schedule=selected_schedule,
        daily_profiles=daily_profiles,
    )


def validate_calendar(calendar: pd.DataFrame) -> int:
    if "datetime" not in calendar or "day_flag" not in calendar:
        raise ValueError(
            "Emulator v1 calendar requires datetime and day_flag columns"
        )
    index = pd.DatetimeIndex(
        pd.to_datetime(calendar["datetime"], errors="raise")
    )
    if index.has_duplicates or not index.is_monotonic_increasing:
        raise ValueError(
            "Emulator v1 calendar timestamps must be unique and ordered"
        )
    if len(index) > 1 and not (
        np.diff(index.asi8) == V1_TIMESTEP.value
    ).all():
        raise ValueError(
            "Emulator v1 supports only consecutive 15-minute timesteps"
        )
    if not index.equals(index.floor(V1_TIMESTEP)):
        raise ValueError(
            "Emulator v1 calendar timestamps must align to the 15-minute grid"
        )
    if len(index) % TIMESTEPS_PER_DAY:
        raise ValueError(
            "Emulator v1 calendar must contain exactly 96 quarter-hour "
            "timesteps for every day"
        )
    return len(index) // TIMESTEPS_PER_DAY

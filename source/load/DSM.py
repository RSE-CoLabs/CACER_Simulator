from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import random

import pandas as pd

from source.load.emulator_v1 import (
    ScheduleContext,
    DiagnosticCallback,
    SchedulingDiagnostic,
    V1Schedule,
    select_daily_activation,
    select_number_of_uses,
    select_start_times,
    validate_calendar,
    validate_v1_timestep_table,
)


FLEXIBLE_APPLIANCES = ("washing_machine", "dish_washer")


@dataclass(frozen=True, slots=True)
class DsmInputs:
    appliance_profiles: pd.DataFrame
    usage_probabilities: pd.DataFrame
    number_of_uses_probabilities: pd.DataFrame
    weekly_usage_probabilities: pd.DataFrame

    def __post_init__(self) -> None:
        tables = {
            "appliance_profiles": self.appliance_profiles,
            "usage_probabilities": self.usage_probabilities,
            "number_of_uses_probabilities": (
                self.number_of_uses_probabilities
            ),
            "weekly_usage_probabilities": self.weekly_usage_probabilities,
        }
        invalid = [
            name
            for name, table in tables.items()
            if not isinstance(table, pd.DataFrame)
        ]
        if invalid:
            raise TypeError(f"DSM inputs must be pandas DataFrames: {invalid}")
        validate_v1_timestep_table(
            self.appliance_profiles,
            "DSM appliance_profiles",
        )
        validate_v1_timestep_table(
            self.usage_probabilities,
            "DSM usage_probabilities",
        )


@dataclass(frozen=True, slots=True)
class DsmOptions:
    apply_daily_activation_probability: bool = True
    allow_multiple_daily_uses: bool = True
    flexible_appliances: tuple[str, ...] = FLEXIBLE_APPLIANCES


def _copy_schedule(schedule: V1Schedule) -> V1Schedule:
    return V1Schedule(
        tuple(
            {
                profile_type_id: frame.copy(deep=True)
                for profile_type_id, frame in schedules.items()
            }
            for schedules in schedule.uses
        )
    )


def build_dsm_schedule(
    baseline_schedule: V1Schedule,
    dsm_profile_type_ids: Sequence[str],
    calendar: pd.DataFrame,
    inputs: DsmInputs,
    options: DsmOptions,
    *,
    rng: random.Random,
    diagnostic_callback: DiagnosticCallback | None = None,
) -> V1Schedule:
    if not isinstance(rng, random.Random):
        raise TypeError("rng must be an instance of random.Random")
    num_days = validate_calendar(calendar)

    requested_ids = tuple(dsm_profile_type_ids)
    missing_ids = [
        profile_type_id
        for profile_type_id in requested_ids
        if profile_type_id not in baseline_schedule.uses[0]
    ]
    if missing_ids:
        raise ValueError(
            f"DSM profile type IDs are absent from the baseline schedule: "
            f"{missing_ids}"
        )
    schedule_lengths = {
        len(frame.index)
        for schedules in baseline_schedule.uses
        for frame in schedules.values()
    }
    if schedule_lengths and schedule_lengths != {num_days}:
        raise ValueError(
            "Baseline schedule duration does not match the DSM calendar"
        )

    missing_appliances = [
        appliance
        for appliance in options.flexible_appliances
        if appliance not in inputs.appliance_profiles
        or appliance not in inputs.usage_probabilities
        or appliance not in inputs.number_of_uses_probabilities
    ]
    if missing_appliances:
        raise ValueError(
            f"DSM inputs are missing flexible appliances: {missing_appliances}"
        )
    supported_use_count = len(inputs.number_of_uses_probabilities)
    if len(baseline_schedule.uses) != supported_use_count:
        raise ValueError(
            "Baseline schedule use count does not match DSM number-of-uses "
            "probabilities"
        )

    transformed = _copy_schedule(baseline_schedule)
    cycle_timesteps = (inputs.appliance_profiles != 0).sum()
    washing_machine_weekly_probability = (
        inputs.weekly_usage_probabilities.loc["washing_machines"].copy()
        if "washing_machine" in options.flexible_appliances
        else pd.Series(dtype=float)
    )

    for profile_type_id in requested_ids:
        for appliance in options.flexible_appliances:
            appliance_uses = [
                pd.Series(index=range(num_days), dtype=float)
                for _ in range(supported_use_count)
            ]

            for day in range(num_days):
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

                base_probabilities = inputs.usage_probabilities[
                    appliance
                ].tolist()
                context = ScheduleContext(
                    profile_type_id=profile_type_id,
                    appliance=appliance,
                    day=day,
                    policy="DSM",
                )
                selected_starts = select_start_times(
                    base_probabilities,
                    1,
                    int(cycle_timesteps[appliance]),
                    context=context,
                    rng=rng,
                )

                if options.allow_multiple_daily_uses:
                    number_of_uses = select_number_of_uses(
                        inputs.number_of_uses_probabilities[
                            appliance
                        ].tolist(),
                        rng=rng,
                    )
                    selected_starts = select_start_times(
                        base_probabilities,
                        number_of_uses,
                        int(cycle_timesteps[appliance]),
                        context=context,
                        rng=rng,
                        initial_start_times=selected_starts,
                    )
                for use_index, start in enumerate(selected_starts):
                    appliance_uses[use_index].loc[day] = start
                if diagnostic_callback is not None:
                    diagnostic_callback(
                        SchedulingDiagnostic(
                            profile_type_id=profile_type_id,
                            day=day,
                            appliance=appliance,
                            requested_uses=len(selected_starts),
                            scheduled_uses=len(selected_starts),
                            reason=None,
                        )
                    )

            for use_index, use_series in enumerate(appliance_uses):
                transformed.uses[use_index][profile_type_id][
                    appliance
                ] = use_series

    return transformed

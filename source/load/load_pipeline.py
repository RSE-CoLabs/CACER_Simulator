from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import random
from typing import Any, Literal

import numpy as np
import pandas as pd

from source.data_structures import ConfigResults, LoadPipelineOptions, LoadResults, RunContext
from source.load import source_selector
from source.load.contracts import (
    LoadProviderRequest,
    LoadProviderResult,
    validate_profile_table,
)
from source.load.load_providers import (
    build_external_profiles,
    build_supplied_profiles,
)


ExecutionMode = Literal["disabled", "external", "generated"]
ProviderFunction = Callable[..., LoadProviderResult]


@dataclass(frozen=True, slots=True)
class ResolvedLoadRequest:
    mode: ExecutionMode
    public_mode: str
    provider_request: LoadProviderRequest


def _build_generated_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: random.Random | None,
    numpy_rng: np.random.RandomState | None,
) -> LoadProviderResult:
    if python_rng is None:
        raise TypeError("Generated load profiles require a Python RNG")
    return source_selector.build_generated_profiles(
        request,
        python_rng=python_rng,
        numpy_rng=numpy_rng,
    )


LOAD_PROVIDERS: dict[ExecutionMode, ProviderFunction] = {
    "disabled": build_supplied_profiles,
    "external": build_external_profiles,
    "generated": _build_generated_profiles,
}


def run_load_pipeline(
    run_context: RunContext,
    config_results: ConfigResults,
    upstream_results: Any | None = None,
    options: LoadPipelineOptions | None = None,
) -> LoadResults:
    """Resolve, execute, validate, persist, and return the load result."""
    request = resolve_load_request(
        run_context,
        config_results,
        upstream_results=upstream_results,
        options=options,
    )
    python_rng, numpy_rng = _create_provider_rngs(request)
    provider_result = LOAD_PROVIDERS[request.mode](
        request.provider_request,
        python_rng=python_rng,
        numpy_rng=numpy_rng,
    )
    provider_result = _validate_provider_result(request, provider_result)
    artifacts = persist_load_profiles(request, provider_result)
    return build_load_results(request, provider_result, artifacts)


def resolve_load_request(
    run_context: RunContext,
    config_results: ConfigResults,
    *,
    upstream_results: Any | None = None,
    options: LoadPipelineOptions | None = None,
) -> ResolvedLoadRequest:
    """Resolve public options into one provider request."""
    selected_options = options or run_context.options.load
    supplied_value = selected_options.settings.get("profiles", upstream_results)
    if config_results.normalized is None:
        raise ValueError("The load pipeline requires normalized configuration")
    calendar = config_results.normalized.calendars.calendar
    request_settings = dict(selected_options.settings)
    if supplied_value is not None:
        request_settings["profiles"] = supplied_value
    public_mode = selected_options.mode
    mode: ExecutionMode
    profile_type_ids: tuple[str, ...]
    if public_mode == "disabled":
        mode = "disabled"
        profile_type_ids = ()
    elif public_mode == "external":
        mode = "external"
        profile_type_ids = ()
    else:
        mode = "generated"
        profile_type_ids = tuple(
            profile_type_id
            for profile_type_id, profile_type in (
                config_results.normalized.registries.user_types.items()
            )
            if bool(profile_type["consuming"])
        )
        request_settings = {
            **config_results.configuration,
            **request_settings,
        }
    return ResolvedLoadRequest(
        mode=mode,
        public_mode=public_mode,
        provider_request=LoadProviderRequest(
            run_context=run_context,
            config_results=config_results,
            calendar=calendar,
            profile_type_ids=profile_type_ids,
            settings=request_settings,
        ),
    )


def _create_provider_rngs(
    request: ResolvedLoadRequest,
) -> tuple[random.Random | None, np.random.RandomState | None]:
    if request.mode != "generated":
        return None, None
    seed = request.provider_request.run_context.random_seed
    return random.Random(seed), np.random.RandomState(seed)


def _validate_provider_result(
    request: ResolvedLoadRequest,
    result: LoadProviderResult,
) -> LoadProviderResult:
    expected_ids = (
        request.provider_request.profile_type_ids
        if request.mode == "generated"
        else None
    )
    profiles = validate_profile_table(
        result.profiles,
        request.provider_request.calendar,
        expected_ids,
    )
    baseline_profiles = (
        validate_profile_table(
            result.baseline_profiles,
            request.provider_request.calendar,
            expected_ids,
        )
        if result.baseline_profiles is not None
        else None
    )
    return LoadProviderResult(
        profiles=profiles,
        baseline_profiles=baseline_profiles,
        schedules=result.schedules,
        provenance=result.provenance,
    )


def persist_load_profiles(
    request: ResolvedLoadRequest,
    result: LoadProviderResult,
) -> tuple[Path, ...]:
    """Persist enabled load outputs; disabled supplied mode remains in-memory."""
    if request.mode == "disabled":
        return ()
    output = request.provider_request.run_context.load_output
    artifact = output / "load_profiles.csv"
    result.profiles.to_csv(artifact)
    artifacts = [artifact]
    if result.baseline_profiles is not None:
        baseline_artifact = output / "baseline_load_profiles.csv"
        result.baseline_profiles.to_csv(baseline_artifact)
        artifacts.append(baseline_artifact)
    return tuple(artifacts)


def build_load_results(
    request: ResolvedLoadRequest,
    provider_result: LoadProviderResult,
    artifacts: tuple[Path, ...],
) -> LoadResults:
    """Build the public cross-domain load result."""
    baseline_available = provider_result.baseline_profiles is not None
    result_profiles = {"load": provider_result.profiles}
    if baseline_available:
        result_profiles["baseline_load"] = provider_result.baseline_profiles
    active_profile = (
        "supplied"
        if request.mode == "disabled"
        else "external"
        if request.mode == "external"
        else "dsm"
        if baseline_available
        else "baseline"
    )
    return LoadResults(
        profiles=result_profiles,
        schedules=provider_result.schedules,
        artifacts=artifacts,
        metadata={
            "domain": "load",
            "enabled": request.mode != "disabled",
            "mode": request.public_mode,
            "scenario": (
                "dsm_active" if baseline_available else "baseline"
            ),
            "active_profile": active_profile,
            "baseline_available": baseline_available,
            "profile_sources": dict(provider_result.provenance),
            "random_seed": request.provider_request.run_context.random_seed,
            "resolution": _resolution_label(
                request.provider_request.config_results
            ),
            "status": "completed",
        },
    )


def _resolution_label(config_results: ConfigResults) -> str | None:
    if config_results.normalized is None:
        return None
    frequency = pd.Timedelta(
        config_results.normalized.domain_objects.simulation.index_frequency
    )
    total_minutes = frequency.total_seconds() / 60
    if total_minutes.is_integer():
        return f"{int(total_minutes)}min"
    return str(frequency)

# Architecture: Coordinate raw configuration loading, normalization, and snapshot outputs.

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import pandas as pd
import yaml

from source.config.initialization import initialize_configuration
from source.config.input_readers import read_configuration_source
from source.config.utilities import selected_config_path
from source.config.validation import validate_inputs
from source.data_structures import (
    ConfigResults,
    PipelineOptions,
    RunContext,
)


# Architecture: Load and normalize configuration inputs, then package the stage result.

def run_config_pipeline(
    run_context: RunContext,
    config_results: ConfigResults | None = None,
    upstream_results: Any | None = None,
    options: PipelineOptions | None = None,
) -> ConfigResults:
    selected_options = options or run_context.options.config
    if not selected_options.enabled:
        results = config_results or ConfigResults()
        results.metadata.update(
            {
                "domain": "config",
                "enabled": False,
                "version": selected_options.version,
                "status": "disabled",
            }
        )
        return results

    config_path = _config_path(run_context, selected_options.settings)
    validation = validate_inputs(run_context, config_path=config_path)
    validation.raise_for_errors()
    validation_warnings = tuple(
        issue.render() for issue in validation.warnings
    )
    source = read_configuration_source(run_context.input_root, config_path)
    settings = source.settings

    normalized = initialize_configuration(
        settings,
        source.tariff_periods,
        source.user_rows,
        source.building_properties,
        source.heat_pump_properties,
    )
    artifacts = _save_configuration_snapshot(run_context.config_output, normalized)
    results = config_results or ConfigResults()
    results.configuration = settings
    results.calendars = {
        "calendar": normalized.calendars.calendar,
        "monthly_calendar": normalized.calendars.monthly_calendar,
    }
    results.registries = {
        "user_types": normalized.registries.user_types,
        "users": normalized.registries.users,
        "cacer_users": normalized.registries.cacer_users,
        "plants": normalized.registries.plants,
        "recap": normalized.recap,
    }
    results.data_structures = {
        "municipalities": source.municipalities,
        "membership_matrix": normalized.matrices.membership,
        "user_entry_matrix": normalized.matrices.user_entry,
        "plant_type_operation_matrix": normalized.matrices.plant_type_operation,
        "plant_operation_matrix": normalized.matrices.plant_operation,
        "domain_objects": normalized.domain_objects,
    }
    results.normalized = normalized
    results.canonical_scenario = source.canonical_scenario
    results.artifacts = artifacts
    results.metadata.update(
        {
            "domain": "config",
            "enabled": True,
            "version": selected_options.version or source.schema_version,
            "status": "completed",
            "input_root": str(run_context.input_root),
            "config_path": str(config_path),
            **source.metadata,
            "input_schema_version": source.schema_version,
            "validation_warnings": validation_warnings,
        }
    )
    return results


# Architecture: Resolve the configuration source selected for this run.

def _config_path(
    run_context: RunContext,
    settings: Mapping[str, Any],
) -> Path:
    return selected_config_path(run_context.input_root, settings)


# Architecture: Persist normalized configuration artifacts for reproducible downstream use.

def _save_configuration_snapshot(
    output_path: Path,
    normalized: Any,
) -> tuple[Path, ...]:
    output_path.mkdir(parents=True, exist_ok=True)
    paths = {
        "configuration": output_path / "configuration.yml",
        "calendar": output_path / "calendar.csv",
        "monthly_calendar": output_path / "monthly_calendar.csv",
        "user_types": output_path / "registry_user_types.yml",
        "users": output_path / "registry_users.yml",
        "users_csv": output_path / "registry_users.csv",
        "plants": output_path / "registry_plants.yml",
        "plants_csv": output_path / "registry_plants.csv",
        "recap": output_path / "recap.yml",
        "membership": output_path / "membership_matrix.csv",
        "user_entry": output_path / "user_entry_matrix.csv",
        "plant_operation": output_path / "plant_operation_matrix.xlsx",
    }

    for key, value in (
        ("configuration", normalized.settings),
        ("user_types", normalized.registries.user_types),
        ("users", normalized.registries.users),
        ("plants", normalized.registries.plants),
        ("recap", normalized.recap),
    ):
        with paths[key].open("w", encoding="utf-8") as stream:
            yaml.safe_dump(dict(value), stream)

    normalized.calendars.calendar.to_csv(paths["calendar"], index=False)
    normalized.calendars.monthly_calendar.to_csv(
        paths["monthly_calendar"],
        index=True,
    )
    pd.DataFrame.from_dict(normalized.registries.users, orient="index").to_csv(
        paths["users_csv"]
    )
    plants = pd.DataFrame.from_dict(
        normalized.registries.plants,
        orient="index",
    )
    plant_specific = [
        column
        for column in ("titolare_POD", "installed_capacity")
        if column in plants.columns
    ]
    base_columns = sorted(
        column
        for column in plants.columns
        if column not in plant_specific
    )
    plants.index.name = "plant_id"
    plants.loc[:, base_columns + plant_specific].to_csv(paths["plants_csv"])
    normalized.matrices.membership.to_csv(paths["membership"])
    normalized.matrices.user_entry.to_csv(paths["user_entry"])
    with pd.ExcelWriter(paths["plant_operation"], engine="xlsxwriter") as writer:
        normalized.matrices.plant_type_operation.to_excel(
            writer,
            sheet_name="plant_type_operation_matrix",
        )
        normalized.matrices.plant_operation.to_excel(
            writer,
            sheet_name="plant_operation_matrix",
        )
    return tuple(paths.values())

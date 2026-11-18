# Architecture: Expose the configuration-stage entry point.

"""Configuration domain."""

from source.config.config_pipeline import run_config_pipeline
from source.config.alternative_a import (
    ALTERNATIVE_A_SCHEMA_VERSION,
    AlternativeAPackage,
    AlternativeAScenarioManifest,
    load_alternative_a_package,
)
from source.config.contracts_v2 import (
    CanonicalScenarioV2,
    ScenarioManifestV2,
)
from source.config.manifest import (
    INPUT_MANIFEST_NAME,
    build_input_manifest,
    write_input_manifest,
)
from source.config.input_readers import (
    ConfigurationSource,
    read_alternative_a_configuration_source,
    read_configuration_source,
)
from source.config.validation import (
    InputValidationError,
    ValidationIssue,
    ValidationReport,
    validate_input_root,
    validate_inputs,
)

__all__ = [
    "ALTERNATIVE_A_SCHEMA_VERSION",
    "AlternativeAPackage",
    "AlternativeAScenarioManifest",
    "InputValidationError",
    "INPUT_MANIFEST_NAME",
    "CanonicalScenarioV2",
    "ConfigurationSource",
    "ScenarioManifestV2",
    "ValidationIssue",
    "ValidationReport",
    "build_input_manifest",
    "load_alternative_a_package",
    "read_alternative_a_configuration_source",
    "read_configuration_source",
    "run_config_pipeline",
    "validate_input_root",
    "validate_inputs",
    "write_input_manifest",
]

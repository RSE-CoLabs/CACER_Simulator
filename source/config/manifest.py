from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from source.config.alternative_a import ALTERNATIVE_A_SCHEMA_VERSION
from source.config.utilities import load_yaml
from source.data_structures import RunContext


INPUT_MANIFEST_NAME = "input_manifest.json"
INPUT_MANIFEST_SCHEMA_VERSION = 1

ALTERNATIVE_A_REFERENCE_DOMAINS = {
    "scenario_data": "config",
    "network_data": "grid",
    "technology_catalog": "energy",
    "load_profiles": "load",
    "climate_catalog": "energy",
    "economic_catalog": "finance",
    "output_presets": "reporting",
}


def write_input_manifest(
    run_context: RunContext,
    config_path: Path,
) -> Path:
    manifest = build_input_manifest(run_context, config_path)
    destination = run_context.run_output / INPUT_MANIFEST_NAME
    destination.write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return destination


def build_input_manifest(
    run_context: RunContext,
    config_path: Path,
) -> dict[str, Any]:
    settings = load_yaml(config_path)
    if settings.get("schema_version") != ALTERNATIVE_A_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported input schema_version "
            f"{settings.get('schema_version')!r} in {config_path}; "
            f"expected {ALTERNATIVE_A_SCHEMA_VERSION!r}"
        )

    resources: dict[Path, dict[str, Any]] = {}
    _add_resource(
        resources,
        config_path,
        domain="config",
        role="central_configuration",
        contract_id="alternative-a-scenario",
    )
    references = settings.get("references", {})
    if not isinstance(references, Mapping):
        raise TypeError(f"Alternative A references must be a mapping: {config_path}")
    for key, domain in ALTERNATIVE_A_REFERENCE_DOMAINS.items():
        value = references.get(key)
        if value is not None:
            _add_resource(
                resources,
                config_path.parent / str(value),
                domain=domain,
                role=key,
                contract_id=f"alternative-a-{key.replace('_', '-')}",
            )
    approval_path = config_path.parent / "default_approval.json"
    if approval_path.is_file():
        _add_resource(
            resources,
            approval_path,
            domain="config",
            role="default_approval",
            contract_id="alternative-a-default-approval",
        )

    entries = [
        _manifest_entry(run_context.input_root, path, metadata)
        for path, metadata in sorted(
            resources.items(),
            key=lambda item: str(item[0]).lower(),
        )
    ]
    return {
        "manifest_schema_version": INPUT_MANIFEST_SCHEMA_VERSION,
        "input_schema_version": ALTERNATIVE_A_SCHEMA_VERSION,
        "run_id": run_context.run_id,
        "input_root": str(run_context.input_root),
        "config_path": str(config_path),
        "files": entries,
    }


def _add_resource(
    resources: dict[Path, dict[str, Any]],
    path: Path,
    *,
    domain: str,
    role: str,
    contract_id: str | None = None,
) -> None:
    resources[path.resolve()] = {
        "domain": domain,
        "role": role,
        "contract_id": contract_id,
        "contract_version": None,
    }


def _manifest_entry(
    input_root: Path,
    path: Path,
    metadata: Mapping[str, Any],
) -> dict[str, Any]:
    exists = path.is_file()
    try:
        display_path = path.relative_to(input_root).as_posix()
        relative_to_input_root = True
    except ValueError:
        display_path = str(path)
        relative_to_input_root = False
    return {
        "path": display_path,
        "relative_to_input_root": relative_to_input_root,
        "domain": metadata["domain"],
        "role": metadata["role"],
        "contract_id": metadata["contract_id"],
        "contract_version": metadata["contract_version"],
        "exists": exists,
        "size_bytes": path.stat().st_size if exists else None,
        "sha256": _sha256(path) if exists else None,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

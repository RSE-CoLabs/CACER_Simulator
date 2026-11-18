from __future__ import annotations

import json
from pathlib import Path

from source.config.contracts_v2 import SCHEMA_MODELS


def write_v2_schemas(destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for filename, model in sorted(SCHEMA_MODELS.items()):
        path = destination / filename
        path.write_text(
            json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written.append(path)
    return written


if __name__ == "__main__":
    write_v2_schemas(Path("input_data") / "schemas" / "v2")

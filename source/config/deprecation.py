from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any
import warnings

from source.config.alternative_a import ALTERNATIVE_A_SCHEMA_VERSION


@dataclass(frozen=True, slots=True)
class InputDeprecation:
    architecture: str
    message: str
    replacement: str
    removal_policy: str

    def as_metadata(self) -> dict[str, str]:
        return asdict(self)


SCHEMA_V1_DEPRECATION = InputDeprecation(
    architecture="schema-v1",
    message=(
        "Input schema v1 is deprecated; use Alternative A through "
        "input_architecture='alternative-a'."
    ),
    replacement="alternative-a",
    removal_policy=(
        "Removal is controlled by explicit operator approval."
    ),
)
def input_deprecation(
    schema_version: Any,
) -> InputDeprecation | None:
    if schema_version == 1:
        return SCHEMA_V1_DEPRECATION
    if schema_version == ALTERNATIVE_A_SCHEMA_VERSION:
        return None
    return None


def warn_if_deprecated(
    schema_version: Any,
    *,
    stacklevel: int = 2,
) -> InputDeprecation | None:
    notice = input_deprecation(schema_version)
    if notice is not None:
        warnings.warn(
            f"{notice.message} {notice.removal_policy}",
            DeprecationWarning,
            stacklevel=stacklevel,
        )
    return notice

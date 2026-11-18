from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from pydantic import ValidationError

from source.config.input_readers import read_alternative_a_configuration_source
from source.config.utilities import resolve_input_path, selected_config_path
from source.data_structures import RunContext, SimulationOptions


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    severity: str
    code: str
    location: str
    message: str

    def render(self) -> str:
        return f"{self.severity.upper()} [{self.code}] {self.location}: {self.message}"


@dataclass(frozen=True, slots=True)
class ValidationReport:
    issues: tuple[ValidationIssue, ...]

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "error")

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "warning")

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def raise_for_errors(self) -> None:
        if self.errors:
            raise InputValidationError(self)


class InputValidationError(ValueError):
    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        lines = [f"Input validation failed with {len(report.errors)} error(s):"]
        lines.extend(f"- {issue.render()}" for issue in report.errors)
        super().__init__("\n".join(lines))


class _Collector:
    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []

    def error(self, code: str, location: str, message: str) -> None:
        self.issues.append(ValidationIssue("error", code, location, message))

    def report(self) -> ValidationReport:
        return ValidationReport(tuple(self.issues))


def validate_inputs(
    run_context: RunContext,
    *,
    domains: object | None = None,
    config_path: Path | None = None,
) -> ValidationReport:
    del domains
    collector = _Collector()
    selected = config_path or selected_config_path(
        run_context.input_root,
        run_context.options.config.settings,
    )
    try:
        read_alternative_a_configuration_source(
            selected.parent,
            input_root=run_context.input_root,
        )
    except ValidationError as error:
        _collect_model_errors(
            error,
            str(selected.parent),
            "invalid-alternative-a-package",
            collector,
        )
    except (OSError, UnicodeError, ValueError, KeyError) as error:
        collector.error(
            "invalid-alternative-a-package",
            str(selected.parent),
            str(error),
        )
    return collector.report()


def validate_input_root(
    input_root: str | Path,
    *,
    repository_root: str | Path | None = None,
    options: SimulationOptions | None = None,
    config_path: str | Path | None = None,
) -> ValidationReport:
    inputs = Path(input_root).resolve()
    repository = Path(repository_root or inputs.parent).resolve()
    context = SimpleNamespace(
        input_root=inputs,
        repository_root=repository,
        options=options or SimulationOptions(),
    )
    selected_config = (
        resolve_input_path(inputs, config_path)
        if config_path is not None
        else None
    )
    return validate_inputs(context, config_path=selected_config)


def _collect_model_errors(
    error: ValidationError,
    location: str,
    code: str,
    collector: _Collector,
) -> None:
    for detail in error.errors(include_url=False):
        field = ".".join(str(part) for part in detail["loc"])
        collector.error(
            code,
            f"{location}:{field}" if field else location,
            detail["msg"],
        )

"""Case configuration validator (DDD §2.2)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .config import CaseConfig


@dataclass(frozen=True)
class ValidationIssue:
    field_path: str
    message: str
    severity: Literal["error", "warning"] = "error"


def validate(case: CaseConfig) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if case.case_meta.dimensions != 3:
        issues.append(ValidationIssue("case_meta.dimensions", "must be 3"))
    if case.case_meta.units != "SI":
        issues.append(ValidationIssue("case_meta.units", "currently only SI supported"))

    if case.materials.fluid.density <= 0:
        issues.append(ValidationIssue("materials.fluid.density", "must be > 0"))
    if case.materials.fluid.gravity <= 0:
        issues.append(ValidationIssue("materials.fluid.gravity", "must be > 0"))

    if not case.geometry.artifacts:
        issues.append(ValidationIssue("geometry.artifacts", "at least one artifact required"))

    for i, art in enumerate(case.geometry.artifacts):
        if art.format not in ("stl", "obj", "step"):
            issues.append(
                ValidationIssue(f"geometry.artifacts[{i}].format", f"unsupported format {art.format!r}")
            )
        if not Path(art.path).is_file():
            issues.append(
                ValidationIssue(f"geometry.artifacts[{i}].path", f"file not found: {art.path}")
            )

    if case.geometry.parameters.draft <= 0:
        issues.append(ValidationIssue("geometry.parameters.draft", "must be > 0"))

    fmin, fmax, n = case.execution.frequency_range
    if fmin <= 0:
        issues.append(ValidationIssue("execution.frequency_range[0]", "must be > 0"))
    if fmax <= fmin:
        issues.append(ValidationIssue("execution.frequency_range[1]", "must be > frequency_range[0]"))
    if n < 1:
        issues.append(ValidationIssue("execution.frequency_range[2]", "must be >= 1"))

    for j, beta in enumerate(case.execution.wave_headings):
        if not (0.0 <= beta < 360.0):
            issues.append(
                ValidationIssue(
                    f"execution.wave_headings[{j}]",
                    f"heading must be in [0, 360), got {beta}"
                )
            )

    if case.execution.water_depth not in ("infinite",):
        if not isinstance(case.execution.water_depth, (float, int)) or case.execution.water_depth <= 0:
            issues.append(ValidationIssue("execution.water_depth", 'must be "infinite" or > 0'))

    if case.numerical_method.lid_ratio < 0 or case.numerical_method.lid_ratio > 0.5:
        issues.append(ValidationIssue("numerical_method.lid_ratio", "must be in [0, 0.5]"))
    if case.numerical_method.far_field_threshold < 1.0:
        issues.append(ValidationIssue("numerical_method.far_field_threshold", "must be >= 1.0"))

    return issues
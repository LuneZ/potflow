"""Typed configuration dataclasses for the PotFlow case.

For MVP we use a small, INI/dict-friendly subset of the full case
configuration schema (see IDD §5). All fields carry defaults that allow a
minimal ``stl + draft + frequency range`` case to be expressed
succinctly in Python or via a thin JSON/YAML wrapper.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Sequence


@dataclass(frozen=True)
class CaseMeta:
    case_name: str
    dimensions: int = 3
    units: Literal["SI"] = "SI"
    analysis_type: Literal["frequency_domain", "time_domain"] = "frequency_domain"


@dataclass(frozen=True)
class PhysicalProblem:
    problem_class: Literal["potential_flow"] = "potential_flow"
    time_behavior: Literal["frequency_domain", "time_domain"] = "frequency_domain"


@dataclass(frozen=True)
class GeometryArtifact:
    name: str
    path: Path
    format: Literal["stl", "obj", "step"]
    body_id: int = 0


@dataclass(frozen=True)
class GeometryParameters:
    draft: float                       # metres
    lcg: float = 0.0
    vcg: float = 0.0


@dataclass(frozen=True)
class GeometrySpec:
    source_type: Literal["stl", "obj", "step"]
    artifacts: tuple[GeometryArtifact, ...]
    coordinate_system: str = "right_handed"
    parameters: GeometryParameters = GeometryParameters(draft=1.0)


@dataclass(frozen=True)
class FluidProperties:
    density: float = 1025.0    # kg/m^3
    gravity: float = 9.81      # m/s^2


@dataclass(frozen=True)
class BodyProperties:
    body_id: int = 0
    mass: float = 1.0          # kg
    cog: tuple[float, float, float] = (0.0, 0.0, 0.0)
    draft: float = 1.0
    inertia_matrix: tuple[
        tuple[float, float, float, float, float, float],
        tuple[float, float, float, float, float, float],
        tuple[float, float, float, float, float, float],
        tuple[float, float, float, float, float, float],
        tuple[float, float, float, float, float, float],
        tuple[float, float, float, float, float, float],
    ] = (
        (1.0e6, 0.0, 0.0, 0.0, 0.0, 0.0),
        (0.0, 1.0e6, 0.0, 0.0, 0.0, 0.0),
        (0.0, 0.0, 1.0e6, 0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0, 1.0e6, 0.0, 0.0),
        (0.0, 0.0, 0.0, 0.0, 1.0e6, 0.0),
        (0.0, 0.0, 0.0, 0.0, 0.0, 1.0e6),
    )


@dataclass(frozen=True)
class MaterialSet:
    fluid: FluidProperties = FluidProperties()
    bodies: tuple[BodyProperties, ...] = (BodyProperties(),)


@dataclass(frozen=True)
class ExecutionSpec:
    frequency_range: tuple[float, float, int]   # (min, max, count) — rad/s
    wave_headings: tuple[float, ...]
    water_depth: float | Literal["infinite"] = "infinite"
    output_dir: Path = Path("C-run")


@dataclass(frozen=True)
class NumericalMethod:
    formulation: Literal["BEM_frequency_domain"] = "BEM_frequency_domain"
    greens_function: Literal["infinite_depth", "finite_depth"] = "infinite_depth"
    panel_method: Literal["constant"] = "constant"
    irregular_freq_removal: bool = False   # off in MVP
    lid_ratio: float = 0.2
    far_field_threshold: float = 5.0


@dataclass(frozen=True)
class CaseConfig:
    case_meta: CaseMeta
    physical_problem: PhysicalProblem
    geometry: GeometrySpec
    materials: MaterialSet
    execution: ExecutionSpec
    numerical_method: NumericalMethod = NumericalMethod()
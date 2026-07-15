"""Typed configuration dataclasses for the PotFlow case.

For MVP we use a small, dict-friendly subset of the full case
configuration schema (see IDD §5). All fields carry defaults that allow a
minimal ``stl + draft + frequency range`` case to be expressed
succinctly in a TOML file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Sequence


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

    # ------------------------------------------------------------------
    # Factory methods
    # ------------------------------------------------------------------

    @classmethod
    def from_toml(cls, path: Path) -> CaseConfig:
        """Load a case configuration from a TOML file.

        Parameters
        ----------
        path : Path
            Path to a ``.toml`` case file.

        Returns
        -------
        CaseConfig
            Parsed and validated configuration.
        """
        try:
            import tomllib
        except ModuleNotFoundError:
            import tomli as tomllib  # type: ignore[no-redef]

        with open(path, "rb") as fh:
            data = tomllib.load(fh)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CaseConfig:
        """Construct a CaseConfig from a (possibly camelCase) dictionary.

        This is the canonical parsing entry-point used by both
        :meth:`from_toml` and any future JSON / YAML loader.
        """
        d = _keys_to_snake(data)
        return cls(
            case_meta=_build_case_meta(d.get("case_meta", {})),
            physical_problem=_build_physical_problem(d.get("physical_problem", {})),
            geometry=_build_geometry_spec(d.get("geometry", {})),
            materials=_build_material_set(d.get("materials", {})),
            execution=_build_execution_spec(d.get("execution", {})),
            numerical_method=_build_numerical_method(d.get("numerical_method", {})),
        )


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------

_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _camel_to_snake(name: str) -> str:
    return _CAMEL_RE.sub("_", name).lower()


def _keys_to_snake(obj: Any) -> Any:
    """Recursively convert dict keys from camelCase to snake_case."""
    if isinstance(obj, dict):
        return {_camel_to_snake(k): _keys_to_snake(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_keys_to_snake(v) for v in obj]
    return obj


def _build_case_meta(d: dict[str, Any]) -> CaseMeta:
    return CaseMeta(
        case_name=d["case_name"],
        dimensions=d.get("dimensions", 3),
        units=d.get("units", "SI"),
        analysis_type=d.get("analysis_type", "frequency_domain"),
    )


def _build_physical_problem(d: dict[str, Any]) -> PhysicalProblem:
    return PhysicalProblem(
        problem_class=d.get("problem_class", "potential_flow"),
        time_behavior=d.get("time_behavior", "frequency_domain"),
    )


def _build_geometry_artifact(d: dict[str, Any]) -> GeometryArtifact:
    return GeometryArtifact(
        name=d["name"],
        path=Path(d["path"]),
        format=d["format"],
        body_id=d.get("body_id", 0),
    )


def _build_geometry_params(d: dict[str, Any]) -> GeometryParameters:
    return GeometryParameters(
        draft=d.get("draft", 1.0),
        lcg=d.get("lcg", 0.0),
        vcg=d.get("vcg", 0.0),
    )


def _build_geometry_spec(d: dict[str, Any]) -> GeometrySpec:
    artifacts = tuple(_build_geometry_artifact(a) for a in d.get("artifacts", []))
    params = _build_geometry_params(d.get("parameters", {}))
    return GeometrySpec(
        source_type=d.get("source_type", artifacts[0].format if artifacts else "stl"),
        artifacts=artifacts,
        coordinate_system=d.get("coordinate_system", "right_handed"),
        parameters=params,
    )


def _build_fluid_properties(d: dict[str, Any]) -> FluidProperties:
    return FluidProperties(
        density=d.get("density", 1025.0),
        gravity=d.get("gravity", 9.81),
    )


def _build_body_properties(d: dict[str, Any]) -> BodyProperties:
    cog = d.get("cog", (0.0, 0.0, 0.0))
    if isinstance(cog, list):
        cog = tuple(cog)
    return BodyProperties(
        body_id=d.get("body_id", 0),
        mass=d.get("mass", 1.0),
        cog=cog,
        draft=d.get("draft", 1.0),
        inertia_matrix=d.get("inertia_matrix", BodyProperties.inertia_matrix),
    )


def _build_material_set(d: dict[str, Any]) -> MaterialSet:
    bodies = tuple(_build_body_properties(b) for b in d.get("bodies", []))
    return MaterialSet(
        fluid=_build_fluid_properties(d.get("fluid", {})),
        bodies=bodies if bodies else (BodyProperties(),),
    )


def _build_execution_spec(d: dict[str, Any]) -> ExecutionSpec:
    freq = d.get("frequency_range", (0.5, 2.0, 10))
    if isinstance(freq, list):
        freq = tuple(freq)
    headings = d.get("wave_headings", (0.0,))
    if isinstance(headings, list):
        headings = tuple(headings)
    return ExecutionSpec(
        frequency_range=freq,
        wave_headings=headings,
        water_depth=d.get("water_depth", "infinite"),
        output_dir=Path(d.get("output_dir", "C-run")),
    )


def _build_numerical_method(d: dict[str, Any]) -> NumericalMethod:
    return NumericalMethod(
        formulation=d.get("formulation", "BEM_frequency_domain"),
        greens_function=d.get("greens_function", "infinite_depth"),
        panel_method=d.get("panel_method", "constant"),
        irregular_freq_removal=d.get("irregular_freq_removal", False),
        lid_ratio=d.get("lid_ratio", 0.2),
        far_field_threshold=d.get("far_field_threshold", 5.0),
    )
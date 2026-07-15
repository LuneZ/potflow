"""Case configuration & pipeline orchestration (L3).

This MVP-clipped module reads a minimal OpenFOAM-style case configuration
and exposes it as a typed :class:`CaseConfig`. Full caseDict parsing will
follow the IDD §5 schema in core release; the MVP accepts a small set of
keywords needed by the frequency-domain solver.
"""

from __future__ import annotations

from .config import (
    BodyProperties,
    CaseConfig,
    CaseMeta,
    ExecutionSpec,
    FluidProperties,
    GeometryArtifact,
    GeometryParameters,
    GeometrySpec,
    MaterialSet,
    NumericalMethod,
    PhysicalProblem,
)
from .pipeline import solve_frequency_domain
from .validator import validate

__all__ = [
    "CaseConfig",
    "CaseMeta",
    "PhysicalProblem",
    "GeometryArtifact",
    "GeometryParameters",
    "GeometrySpec",
    "MaterialSet",
    "BodyProperties",
    "FluidProperties",
    "ExecutionSpec",
    "NumericalMethod",
    "CaseConfig",
    "validate",
    "solve_frequency_domain",
]
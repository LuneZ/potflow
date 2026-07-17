"""Top-level exceptions for PotFlow.

The exception hierarchy is documented in DDD §8.1 and IDD §10.1. All public
errors raised by PotFlow are subclasses of :class:`PotflowError`.
"""

from __future__ import annotations


class PotflowError(Exception):
    """Base class for all PotFlow errors.

    Attributes
    ----------
    code : str
        Error ID, e.g. ``"E-CFG-001"``.
    """

    code: str = "E-GEN-000"

    def __init__(self, message: str = "", *, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class CaseConfigError(PotflowError):
    """Case configuration is missing fields, has invalid values, or fails stage-gate."""

    code = "E-CFG-001"


class GeometryError(PotflowError):
    """The input geometry file cannot be read or is degenerate."""

    code = "E-GEO-001"


class MeshError(PotflowError):
    """The panel mesh has quality issues that block solving."""

    code = "E-MES-001"


class GreensFunctionError(PotflowError):
    """Numerical evaluation of the free-surface Green function failed."""

    code = "E-GRN-001"


class SolverError(PotflowError):
    """The linear solver failed (factorization, substitution, etc.)."""

    code = "E-SLV-001"


class SolverDivergenceError(SolverError):
    """The influence matrix is singular or severely ill-conditioned."""

    code = "E-SLV-DVG"


class PotflowIOError(PotflowError):
    """File reading or writing failed."""

    code = "E-IO-001"


class PostprocessingError(PotflowError):
    """Post-processing / plotting / export step failed."""

    code = "E-PST-001"


class InternalError(PotflowError):
    """A bug — propagated to the user with a request to file an issue."""

    code = "E-INT-001"


__all__ = [
    "PotflowError",
    "CaseConfigError",
    "GeometryError",
    "MeshError",
    "GreensFunctionError",
    "SolverError",
    "SolverDivergenceError",
    "PotflowIOError",
    "PostprocessingError",
    "InternalError",
]
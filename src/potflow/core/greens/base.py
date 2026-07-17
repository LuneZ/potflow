"""Abstract base class & parameter containers for the free-surface Green function.

Mathematical convention
-----------------------
Let ``x = (x, y, z)`` be the field point and ``xi = (xi, eta, zeta)`` the
source point. Following Newman (1985) and DDD §4.1 we use

::

    r  = |x - xi|                       (field-source distance)
    r' = |x - xi'|,  xi' = (xi, eta, -zeta)  (image about z = 0)
    R  = sqrt((x-xi)^2 + (y-eta)^2)    (horizontal distance)
    nu = omega^2 / g                    (wave number, infinite depth)

The free-surface Green function is the sum of the Rankine (1/r + 1/r')
part plus an oscillatory integral. Concrete implementations are free to
partition the evaluation domain (near / mid / far) as they please.

All return arrays are complex128 with shape (M, N) where M is the number
of field points and N the number of source points.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True)
class GreenParams:
    """Parameters passed to :meth:`GreenFunctionBase.evaluate`."""

    omega: float            # rad/s, > 0
    gravity: float          # m/s^2, > 0
    water_depth: float | Literal["infinite"] = "infinite"

    @property
    def nu(self) -> float:
        return self.omega * self.omega / self.gravity


@dataclass(frozen=True)
class GreensResult:
    """Output of :meth:`GreenFunctionBase.evaluate`."""

    G: np.ndarray              # (M, N) complex128
    dG_dn_field: np.ndarray  # (M, N) complex128  dG/dn at field point
    dG_dn_source: np.ndarray # (M, N) complex128  dG/dn at source point


class GreenFunctionBase(ABC):
    """Strategy interface for Green-function evaluation.

    Subclasses must implement :meth:`evaluate`. Implementations are free to
    use any partitioning of field space (near / mid / far) and any numerical
    scheme (asymptotic, quadrature, series).
    """

    name: str = "abstract"

    @abstractmethod
    def evaluate(
        self,
        field_points: np.ndarray,     # (M, 3)
        source_points: np.ndarray,    # (N, 3)
        field_normals: np.ndarray,     # (M, 3)
        source_normals: np.ndarray,   # (N, 3)
        params: GreenParams,
        elementwise: bool = False,
    ) -> GreensResult:
        """Evaluate G and its normal derivatives at all (field, source) pairs.

        When ``elementwise=True`` and M == N, only the paired (k, k) entries
        are computed, avoiding the O(M×N) pairwise matrix.
        """
        raise NotImplementedError


# Registry for user-extensible Green functions
_REGISTRY: dict[str, type[GreenFunctionBase]] = {}


def register_greens(name: str):
    """Class decorator to register a Green-function implementation."""

    def deco(cls: type[GreenFunctionBase]) -> type[GreenFunctionBase]:
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return deco


def create_greens(name: str) -> GreenFunctionBase:
    """Instantiate a registered Green-function implementation by name."""
    try:
        cls = _REGISTRY[name]
    except KeyError as exc:  # pragma: no cover - defensive
        raise KeyError(
            f"Unknown Green function {name!r}; registered: {sorted(_REGISTRY)}"
        ) from exc
    return cls()
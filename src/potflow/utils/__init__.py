"""Common type aliases and small utility helpers shared across PotFlow.

All quantities in SI units unless otherwise specified:
    length  : metre (m)
    mass    : kilogram (kg)
    time    : second (s)
    angle   : radian (rad) — internally; CLI accepts degrees
    density : kg/m^3
    force   : Newton (N)
"""

from __future__ import annotations

from typing import Final

import numpy as np

GRAVITY_DEFAULT: Final[float] = 9.81
"""Default gravitational acceleration in m/s^2."""

SEA_WATER_DENSITY: Final[float] = 1025.0
"""Default sea-water density in kg/m^3."""

EPSILON: Final[float] = 1.0e-12
"""Numerical zero for geometric / panel checks."""

FLOAT_DTYPE: Final[np.dtype] = np.dtype(np.float64)
COMPLEX_DTYPE: Final[np.dtype] = np.dtype(np.complex128)
"""Canonical dtypes used across the numerical core."""

TOL_ADAPTIVE_QUADRATURE: Final[float] = 1.0e-8
"""Default tolerance for adaptive Gauss-Legendre quadrature in Green function."""


__all__ = [
    "GRAVITY_DEFAULT",
    "SEA_WATER_DENSITY",
    "EPSILON",
    "FLOAT_DTYPE",
    "COMPLEX_DTYPE",
    "TOL_ADAPTIVE_QUADRATURE",
]
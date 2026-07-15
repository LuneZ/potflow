"""6-DOF frequency-domain equation of motion (RAO) — DDD §5.4."""

from __future__ import annotations

import numpy as np


def solve_motion(
    mass_matrix: np.ndarray,            # (6, 6)
    added_mass: np.ndarray,             # (6, 6)
    damping: np.ndarray,                # (6, 6)
    hydrostatic_stiffness: np.ndarray,  # (6, 6)
    excitation: np.ndarray,             # (6,) complex
    omega: float,
) -> np.ndarray:
    """Solve ``[-ω²(M + A) - iω B + C] ζ = F`` and return ζ (6,) complex128."""
    H = (
        -omega * omega * (mass_matrix + added_mass)
        - 1j * omega * damping
        + hydrostatic_stiffness
    ).astype(np.complex128)
    return np.linalg.solve(H, excitation.astype(np.complex128))
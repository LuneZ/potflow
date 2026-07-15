"""Complex linear system solver (DDD §4.5).

Thin wrapper around ``scipy.linalg.lu_factor`` / ``lu_solve`` providing
condition-number diagnostics and the ability to solve multiple right-hand
sides with a single factorisation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.linalg

from ..errors import SolverDivergenceError


@dataclass(frozen=True)
class SolverFactorization:
    lu: np.ndarray
    piv: np.ndarray
    N: int


def factorize(D: np.ndarray, cond_warn: float = 1.0e12) -> SolverFactorization:
    """LU-factorise ``D`` (a complex square matrix).

    Raises
    ------
    SolverDivergenceError
        If the matrix is singular or condition number > ``cond_warn``.
    ValueError
        If ``D`` is not square.
    """
    D = np.asarray(D)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        raise ValueError(f"D must be square, got shape {D.shape}")
    N = D.shape[0]

    if N == 0:
        return SolverFactorization(lu=np.empty((0, 0), dtype=np.complex128),
                                    piv=np.empty(0, dtype=np.int32), N=0)

    # Estimate condition number to catch obvious ill-conditioning.
    # Computing the exact 2-norm condition number is O(N^3), but since
    # factorize already takes O(N^3) we can afford a `cond` call here.
    # For large matrices we skip cond (too expensive).
    if N <= 1024:
        cond = np.linalg.cond(D)
        if not np.isfinite(cond) or cond > cond_warn:
            raise SolverDivergenceError(
                f"Influence matrix ill-conditioned: cond={cond:.3e}"
            )

    lu, piv = scipy.linalg.lu_factor(D)
    return SolverFactorization(lu=lu, piv=piv, N=N)


def solve(fac: SolverFactorization, rhs: np.ndarray) -> np.ndarray:
    """Solve ``D x = rhs`` for one or more right-hand sides using existing factorisation.

    ``rhs`` shape is ``(N,)`` or ``(N, K)``.
    """
    rhs = np.asarray(rhs)
    return scipy.linalg.lu_solve((fac.lu, fac.piv), rhs)


def solve_many(fac: SolverFactorization, rhs_multiple: np.ndarray) -> np.ndarray:
    """Solve with multiple right-hand sides at once. ``rhs_multiple`` shape (N, K)."""
    return solve(fac, rhs_multiple)
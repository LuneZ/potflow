"""BEM numerical core — Green functions, influence matrices, linear solver, HDB (L1)."""

from __future__ import annotations

from .greens import GreenFunctionBase, GreenParams, GreensResult, InfiniteDepthGreensFunction
from .influence import InfluenceMatrices, hess_smith_D_self, hess_smith_S_self, influence_matrix
from .solver import SolverFactorization, factorize, solve, solve_many

__all__ = [
    "GreenFunctionBase",
    "GreenParams",
    "GreensResult",
    "InfiniteDepthGreensFunction",
    "InfluenceMatrices",
    "hess_smith_S_self",
    "hess_smith_D_self",
    "influence_matrix",
    "SolverFactorization",
    "factorize",
    "solve",
    "solve_many",
]
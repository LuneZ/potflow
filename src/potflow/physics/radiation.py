"""Radiation problem — 6-DOF rigid body oscillation in still water.

Implements DDD §5.1. Returns the radiation potential per mode plus the
added-mass and damping matrices.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core.solver import SolverFactorization, solve_many
from ..mesh import Mesh


@dataclass(frozen=True)
class BodyProperties:
    """Minimal body properties needed by the radiation kernel."""

    mass: float                                   # kg
    cog: tuple[float, float, float]               # metres
    inertia_matrix: tuple[tuple[float, ...], ...]  # 6×6 in body-fixed axes
    draft: float                                  # metres


def rigid_body_velocity(mesh: Mesh, cog: np.ndarray, mode: int) -> np.ndarray:
    """Return shape (N,) normal velocity induced by unit-amplitude motion in ``mode``.

    mode 1 -> surge (translation +x)
    mode 2 -> sway  (translation +y)
    mode 3 -> heave (translation +z)
    mode 4 -> roll  (rotation around x through cog)
    mode 5 -> pitch (rotation around y through cog)
    mode 6 -> yaw   (rotation around z through cog)
    """
    centers = mesh.centers
    normals = mesh.normals
    r = centers - cog

    if mode == 1:
        u = np.broadcast_to(np.array([1.0, 0.0, 0.0]), centers.shape)
    elif mode == 2:
        u = np.broadcast_to(np.array([0.0, 1.0, 0.0]), centers.shape)
    elif mode == 3:
        u = np.broadcast_to(np.array([0.0, 0.0, 1.0]), centers.shape)
    elif mode == 4:  # roll: ω × r = (1, 0, 0) × r
        u = np.cross(np.array([1.0, 0.0, 0.0]), r)
    elif mode == 5:  # pitch
        u = np.cross(np.array([0.0, 1.0, 0.0]), r)
    elif mode == 6:  # yaw
        u = np.cross(np.array([0.0, 0.0, 1.0]), r)
    else:
        raise ValueError(f"mode must be 1..6, got {mode}")

    return np.einsum("ij,ij->i", u, normals)


def solve_radiation(
    S: np.ndarray,
    fac: SolverFactorization,
    mesh: Mesh,
    cog: np.ndarray,
) -> np.ndarray:
    """Return radiation potential per mode, shape (N, 6) complex128.

    The integral equation is ``D φ = S ∂φ/∂n``. For each mode j,
    ``∂φ_j/∂n = n̂·u_j`` (unit amplitude).
    """
    N = mesh.n_panels
    rhs_velocity = np.zeros((N, 6), dtype=np.float64)
    for mode in range(1, 7):
        rhs_velocity[:, mode - 1] = rigid_body_velocity(mesh, cog, mode)
    rhs = S @ rhs_velocity
    return solve_many(fac, rhs).astype(np.complex128)


def added_mass_damping(
    phi_radiation: np.ndarray,
    mesh: Mesh,
    cog: np.ndarray,
    omega: float,
    rho: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (A_6×6, B_6×6) from the radiation potential.

    Standard formula (Newman 1977):

        A(ω) + B(ω) / (iω) = -ρ ∫_S φ_j (∂φ_i / ∂n) dS

    i.e. for unit-amplitude radiation modes,
    ``A + (i/ω) B = -ρ Σ_n φ_j(n) * (∂φ_i/∂n)(n) * A_n``.

    Because ``∂φ_i/∂n`` is real (= n · u_i), the integral is a Hermitian matrix.

    Note the sign convention used here:
        CoeffComplex[mode_i, mode_j] = -ρ * Σ_n φ_j(n) * (n·u_i)_n * area_n
        A = real(CoeffComplex)
        B = -ω * imag(CoeffComplex)     [sign from i in exp(-iωt)]
    """
    N = mesh.n_panels
    u_normal = np.zeros((N, 6), dtype=np.float64)
    for mode in range(1, 7):
        u_normal[:, mode - 1] = rigid_body_velocity(mesh, cog, mode)

    # Weighted sum over panels
    w = mesh.areas[:, None]
    # integral[phi_j * (n u_i)] per panel = sum_n φ_j * (n·u_i) * area
    # set integrand[i,j] = sum_n φ_j[n] * u_normal[i,n] * area[n]
    integrand = (phi_radiation * u_normal) * w  # contribution per panel
    integrated = integrand.T @ np.ones((N, 1))  # sum over panels -> collapse 0
    # That gives sum_n u_normal[i,n] * phi_radiation[n,j] * w[n]
    integrated_matrix = u_normal.T @ (phi_radiation * w)  # (6, 6)
    coeff = -rho * integrated_matrix
    A = np.real(coeff)
    B = -omega * np.imag(coeff)
    # Symmetrise (only exactly on symmetric body, useful in general)
    A = 0.5 * (A + A.T)
    B = 0.5 * (B + B.T)
    return A, B
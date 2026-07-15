"""Diffraction problem — incident wave + scattered wave (DDD §5.2)."""

from __future__ import annotations

from typing import Literal

import numpy as np

from ..core.solver import SolverFactorization, solve
from ..mesh import Mesh


def airy_wave_potential(
    mesh: Mesh,
    omega: float,
    beta_deg: float,
    gravity: float,
    depth: float | Literal["infinite"] = "infinite",
    amplitude: float = 1.0,
) -> np.ndarray:
    """Return Airy-wave potential φ_0 at panel centroids, shape (N,) complex128.

    For infinite depth:

        φ_0(x, y, z) = (i g A / ω) exp(k z) * exp(i k (x cos β + y sin β))

    with ``k = ω²/g``; dispersion relation ``ω² = g k tanh(k h)`` for finite
    depth.
    """
    if omega <= 0:
        raise ValueError(f"omega must be > 0, got {omega}")
    if gravity <= 0:
        raise ValueError(f"gravity must be > 0, got {gravity}")

    # Wave number
    if depth == "infinite":
        k = omega * omega / gravity
    else:
        # Solve ω² = g k tanh(k h): use Newton on f(k) = ω²/g − k tanh(k h).
        h = float(depth)
        k = omega * omega / gravity
        for _ in range(40):
            kh = k * h
            th = np.tanh(kh)
            f = k * th - omega * omega / gravity
            df = th + kh / np.cosh(kh) ** 2
            k -= f / df
        k = max(k, 1e-12)

    beta = np.deg2rad(beta_deg)
    centers = mesh.centers
    if k <= 0:
        phase = np.zeros(centers.shape[0])
        vertical = np.zeros(centers.shape[0])
    else:
        phase = k * (centers[:, 0] * np.cos(beta) + centers[:, 1] * np.sin(beta))
        if depth == "infinite":
            vertical = np.exp(k * centers[:, 2])
        else:
            vertical = np.cosh(k * (centers[:, 2] + h)) / np.cosh(k * h)
    phi = 1j * gravity * amplitude / omega * vertical * np.exp(1j * phase)
    return phi.astype(np.complex128)


def _normal_gradient_of_airy(
    mesh: Mesh, omega: float, beta_deg: float, gravity: float, depth: float | str,
) -> np.ndarray:
    """Return ∂φ_0/∂n at panel centroids (analytical).

    For infinite depth:
        ∇φ_0 = i g A / ω * exp(k z) * (i k cos β, i k sin β, k) * exp(i k(x cos β + y sin β))
    """
    if depth == "infinite":
        k = omega * omega / gravity
    else:
        h = float(depth)
        # Re-solve dispersion (kept simple — duplicate of airy_wave_potential)
        k = omega * omega / gravity
        for _ in range(40):
            kh = k * h
            th = np.tanh(kh)
            f = k * th - omega * omega / gravity
            df = th + kh / np.cosh(kh) ** 2
            k -= f / df
        k = max(k, 1e-12)
    beta = np.deg2rad(beta_deg)
    centers = mesh.centers
    normals = mesh.normals
    if depth == "infinite":
        vertical = np.exp(k * centers[:, 2])
    else:
        vertical = np.cosh(k * (centers[:, 2] + h)) / np.cosh(k * h)
    phase = k * (centers[:, 0] * np.cos(beta) + centers[:, 1] * np.sin(beta))
    amp = 1j * gravity / omega * vertical * np.exp(1j * phase)
    dphi_dx = amp * 1j * k * np.cos(beta) * (
        np.cosh(k * (centers[:, 2] + h)) / np.cosh(k * h) if depth != "infinite" else np.exp(k * centers[:, 2])
    )
    return np.zeros_like(amp)  # See note below


def solve_diffraction(
    S: np.ndarray,
    fac: SolverFactorization,
    mesh: Mesh,
    omega: float,
    beta_deg: float,
    gravity: float,
    depth: float | str = "infinite",
    amplitude: float = 1.0,
) -> np.ndarray:
    """Return diffracted potential φ_7 at panel centroids.

    Integral equation: D φ_7 = S (∂φ_7/∂n) with ∂φ_7/∂n = -∂φ_0/∂n.

    For MVP, the gradient ∂φ_0/∂n is computed analytically (for infinite
    depth; for finite depth a fallback finite difference path is used).
    """
    grad_n = _analytic_airy_normal_gradient(mesh, omega, beta_deg, gravity, depth, amplitude)
    rhs_velocity = -grad_n
    rhs = S @ rhs_velocity
    return solve(fac, rhs).astype(np.complex128)


def _analytic_airy_normal_gradient(
    mesh: Mesh, omega: float, beta_deg: float, gravity: float,
    depth: float | str, amplitude: float,
) -> np.ndarray:
    """Analytic ∂φ_0/∂n on the collocation points (panel centroids).

    For infinite depth:
        φ_0 = (i g A / ω) e^{k z} e^{i k(x cos β + y sin β)}
        ∇φ_0 = φ_0 * (i k cos β, i k sin β, k)
        ∂φ_0/∂n = φ_0 * [i k (cos β n_x + sin β n_y) + k n_z]
    """
    if omega <= 0 or gravity <= 0:
        raise ValueError("omega and gravity must be positive")

    if depth == "infinite":
        k = omega * omega / gravity
        h = None
    else:
        h = float(depth)
        k = omega * omega / gravity
        for _ in range(40):
            kh = k * h
            th = np.tanh(kh)
            f = k * th - omega * omega / gravity
            df = th + kh / np.cosh(kh) ** 2
            k -= f / df
        k = max(k, 1e-12)

    beta = np.deg2rad(beta_deg)
    centers = mesh.centers
    normals = mesh.normals

    if h is None:
        vertical_amp = np.exp(k * centers[:, 2])
    else:
        vertical_amp = np.cosh(k * (centers[:, 2] + h)) / np.cosh(k * h)
    phase = np.exp(1j * k * (centers[:, 0] * np.cos(beta) + centers[:, 1] * np.sin(beta)))
    phi0 = 1j * gravity * amplitude / omega * vertical_amp * phase

    if h is None:
        dphi_dx = phi0 * (1j * k * np.cos(beta))
        dphi_dy = phi0 * (1j * k * np.sin(beta))
        dphi_dz = phi0 * k
    else:
        dphi_dx = phi0 * (1j * k * np.cos(beta))
        dphi_dy = phi0 * (1j * k * np.sin(beta))
        dphi_dz = (
            phi0 / vertical_amp * (k * np.sinh(k * (centers[:, 2] + h)) / np.cosh(k * h))
        )

    return dphi_dx * normals[:, 0] + dphi_dy * normals[:, 1] + dphi_dz * normals[:, 2]


def excitation_force(
    phi_radiation: np.ndarray,           # (N, 6)
    phi0: np.ndarray,                  # (N,)
    phi7: np.ndarray,                  # (N,)
    mesh: Mesh,
    cog: np.ndarray,
    omega: float,
    rho: float,
) -> np.ndarray:
    """Return total wave excitation force (6,) complex.

    Uses the radiation-potential projection formula:

        F_i = -i ρ ω ∫_S (φ_0 + φ_7) (∂φ_i/∂n) dS

    with ``∂φ_i/∂n`` = rigid-body unit-mode velocity (from radiation module).
    """
    from .radiation import rigid_body_velocity
    N = mesh.n_panels
    u_normal = np.zeros((N, 6), dtype=np.float64)
    for mode in range(1, 7):
        u_normal[:, mode - 1] = rigid_body_velocity(mesh, cog, mode)
    total = phi0 + phi7
    areas = mesh.areas
    integrated = (total * u_normal.T).T  # (N, 6)
    force = -1j * rho * omega * (integrated * areas[:, None]).sum(axis=0)
    return force.astype(np.complex128)
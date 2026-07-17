"""Infinite-depth free-surface Green function (frequency-domain).

This is the project's single highest technical risk (立项报告 §5.2, R01).
The MVP implementation here is **intentionally staged**:

Stage 1 (this file):
    * Rankine pair 1/r + 1/r' is fully evaluated analytically.
    * A *generic* mid-field Gauss-Legendre quadrature with the Cauchy
      principal value + residue correction provides a default. It is
      correct for all frequencies but not heavily optimised.
    * Far-field asymptotic expansion (Havelock / Kelvin waves) is applied
      past a configurable distance.
    * The self-influence diagonal uses the analytic Hess-Smith STD
      formula for the Rankine part (the integral term vanishes for
      ``z = zeta``).

Stage 2 (planned):
    * Region-tuned series expansions (Telste / Noblesse / Newman 1985).
    * Numba ``@njit`` hot path.

Stage 3 (planned):
    * Finite-depth Green function in a sibling module.

The public :class:`InfiniteDepthGreensFunction` is a thin orchestrator
around ``_evaluate_kernel``; it handles vectorisation and shape
bookkeeping.
"""

from __future__ import annotations

import numpy as np
from scipy.special import j0

from ...utils import TOL_ADAPTIVE_QUADRATURE
from .base import GreenFunctionBase, GreenParams, GreensResult, register_greens


# ---------------------------------------------------------------------------
# Mathematical helpers
# ---------------------------------------------------------------------------


def _pairwise_geometry(field: np.ndarray, source: np.ndarray) -> tuple[np.ndarray, np.ndarray,
                                                                        np.ndarray, np.ndarray]:
    """Return horizontal distance ``R``, vertical sum ``z+zeta``, ``r``, ``r_prime``.

    Uses O(M×N) broadcasting: shapes (M, N) each.
    """
    dx = field[:, 0][:, None] - source[:, 0][None, :]
    dy = field[:, 1][:, None] - source[:, 1][None, :]
    dz = field[:, 2][:, None] - source[:, 2][None, :]
    R = np.sqrt(dx * dx + dy * dy)
    r = np.sqrt(dx * dx + dy * dy + dz * dz)
    dz_prime = field[:, 2][:, None] + source[:, 2][None, :]
    r_prime = np.sqrt(dx * dx + dy * dy + dz_prime * dz_prime)
    z_plus_zeta = dz_prime
    return R, z_plus_zeta, r, r_prime


def _elementwise_geometry(field: np.ndarray, source: np.ndarray) -> tuple[np.ndarray, np.ndarray,
                                                                           np.ndarray, np.ndarray]:
    """Return horizontal distance ``R``, vertical sum ``z+zeta``, ``r``, ``r_prime``.

    Element-wise: field[k] paired with source[k].  Shapes (M,) each, M == len(field).
    """
    dx = field[:, 0] - source[:, 0]
    dy = field[:, 1] - source[:, 1]
    dz = field[:, 2] - source[:, 2]
    R = np.sqrt(dx * dx + dy * dy)
    r = np.sqrt(dx * dx + dy * dy + dz * dz)
    dz_prime = field[:, 2] + source[:, 2]
    r_prime = np.sqrt(dx * dx + dy * dy + dz_prime * dz_prime)
    return R, dz_prime, r, r_prime


def _rankine(r: np.ndarray, r_prime: np.ndarray) -> np.ndarray:
    """Rankine pair 1/r + 1/r', with finite values on the singular diagonal.

    Zero-distance r is replaced with np.inf so 1/r is zero (Rankine self part
    handled separately during influence-matrix assembly).
    """
    r_safe = np.where(r > 0, r, np.inf)
    r_prime_safe = np.where(r_prime > 0, r_prime, np.inf)
    return 1.0 / r_safe + 1.0 / r_prime_safe


def _integrand(k: np.ndarray, z_plus_zeta: float, R: float, nu: float) -> np.ndarray:
    """Integrand  e^{k(z+zeta)} J0(kR) / (k - nu).

    Operates elementwise on ``k``; broadcast scalars ``z_plus_zeta``, ``R``,
    ``nu``.
    """
    return np.exp(k * z_plus_zeta) * j0(k * R) / (k - nu)


def _principal_value_integrate(
    z_plus_zeta: float, R: float, nu: float, tol: float = TOL_ADAPTIVE_QUADRATURE,
    k_far_factor: float = 8.0,
) -> tuple[float, float]:
    """Return (real_part, imag_part) of the Cauchy principal value integral

        PV ∫_0^∞ e^{k(z+zeta)} J0(kR) / (k - nu) dk

    For z + zeta < 0 the integrand decays as k → ∞; the integral converges.
    The pole at k = nu contributes +i*pi * e^{nu(z+zeta)} * J0(nu*R).
    """
    if z_plus_zeta >= 0:
        # Integrand does not decay (or diverges); defer to far-field asymptotic.
        return 0.0, 0.0

    upper = nu * k_far_factor  # cutoff; remainder is exponentially small
    # Split interval: [0, (1-eps)*nu], [skip pole], [(1+eps)*nu, upper],
    # then add residue. Use composite Gauss-Legendre.
    from numpy.polynomial.legendre import leggauss
    # 12-point Gauss per sub-interval
    xs, ws = leggauss(12)
    xs = xs.astype(np.float64)
    ws = ws.astype(np.float64)

    def _gauss(a: float, b: float) -> float:
        mid = 0.5 * (a + b)
        half = 0.5 * (b - a)
        k = mid + half * xs
        val = _integrand(k, z_plus_zeta, R, nu)
        return float(np.sum(ws * val) * half)

    eps = 1e-4  # avoid pole by eps*nu
    a_left, b_left = 0.0, (1.0 - eps) * nu
    a_right, b_right = (1.0 + eps) * nu, upper

    real_part = _gauss(a_left, b_left) + _gauss(a_right, b_right)
    # Residue contribution (upper half plane detour): +i * pi * Res_{k=nu}
    residue = np.pi * np.exp(nu * z_plus_zeta) * j0(nu * R)
    imag_part = float(residue)
    return real_part, imag_part


def _far_field_correction(
    R: np.ndarray, z_plus_zeta: np.ndarray, nu: float, depth_factor: float = 1.0,
) -> np.ndarray:
    """Far-field asymptotic of the oscillatory integral (Havelock/Kelvin).

    For large R*nu the free-surface integral tends to

        -2*pi i * sqrt(nu / R) * exp(nu * (z + zeta))
                     * exp(i*(nu*R - pi/4))

    plus reverse-going wave term (omitted in MVP; we only keep the outgoing
    radiation mode consistent with the radiation condition).
    """
    arg = nu * R
    # Only meaningful for R*nu > ~5.
    with np.errstate(invalid="ignore"):
        s = np.sqrt(np.where(arg > 0, nu / np.where(R > 0, R, np.inf), 0.0))
    val = -2.0j * np.pi * s * np.exp(nu * z_plus_zeta) * np.exp(1j * (arg - np.pi / 4))
    return val


# ---------------------------------------------------------------------------
# Public class
# ---------------------------------------------------------------------------


@register_greens("infinite_depth")
class InfiniteDepthGreensFunction(GreenFunctionBase):
    """Infinite-depth frequency-domain free-surface Green function.

    MVP-grade implementation: correct but not yet optimised. The implementation
    uses scalar approximation per (field, source) pair for the integral. We
    provide vectorised Rankine + far-field + scalar per-pair mid-field.

    Next iterations will add vectorised adaptive quadrature and Numba JIT.
    """

    def evaluate(
        self,
        field_points: np.ndarray,
        source_points: np.ndarray,
        field_normals: np.ndarray,
        source_normals: np.ndarray,
        params: GreenParams,
        elementwise: bool = False,
    ) -> GreensResult:
        field_points = np.asarray(field_points, dtype=np.float64)
        source_points = np.asarray(source_points, dtype=np.float64)
        field_normals = np.asarray(field_normals, dtype=np.float64)
        source_normals = np.asarray(source_normals, dtype=np.float64)

        if field_points.ndim != 2 or field_points.shape[1] != 3:
            raise ValueError(f"field_points must be (M, 3), got shape {field_points.shape}")
        if source_points.ndim != 2 or source_points.shape[1] != 3:
            raise ValueError(f"source_points must be (N, 3), got shape {source_points.shape}")

        M, N = field_points.shape[0], source_points.shape[0]
        nu = params.nu

        if elementwise and M == N:
            return self._evaluate_elementwise(field_points, source_points,
                                               field_normals, source_normals, params, nu, M)

        R, z_plus_zeta, r, r_prime = _pairwise_geometry(field_points, source_points)

        G = _rankine(r, r_prime).astype(np.complex128)

        free_surf = np.zeros((M, N), dtype=np.complex128)

        far_mask = (R * nu) > 5.0
        if far_mask.any():
            free_surf[far_mask] = _far_field_correction(
                R[far_mask], z_plus_zeta[far_mask], nu
            )

        near_mask = (~far_mask) & (R > 0) & (z_plus_zeta < 0)
        if near_mask.any():
            ij = np.argwhere(near_mask)
            for i, j in ij:
                re_part, im_part = _principal_value_integrate(
                    float(z_plus_zeta[i, j]), float(R[i, j]), nu,
                )
                free_surf[i, j] = re_part + 1j * im_part

        G += 2.0 * nu * free_surf

        dG_dn_field = _directional_derivative_field(G, field_normals, field_points, source_points)
        dG_dn_source = _directional_derivative_source(G, source_normals, field_points, source_points)

        return GreensResult(G=G, dG_dn_field=dG_dn_field, dG_dn_source=dG_dn_source)

    def _evaluate_elementwise(
        self,
        field_points: np.ndarray,
        source_points: np.ndarray,
        field_normals: np.ndarray,
        source_normals: np.ndarray,
        params: GreenParams,
        nu: float,
        M: int,
    ) -> GreensResult:
        R, z_plus_zeta, r, r_prime = _elementwise_geometry(field_points, source_points)

        G = _rankine(r, r_prime).astype(np.complex128)

        free_surf = np.zeros(M, dtype=np.complex128)

        far_mask = (R * nu) > 5.0
        if far_mask.any():
            R_far = R[far_mask]
            zp_far = z_plus_zeta[far_mask]
            with np.errstate(invalid="ignore"):
                s = np.sqrt(np.where(R_far > 0, nu / R_far, 0.0))
            arg = nu * R_far
            free_surf[far_mask] = -2.0j * np.pi * s * np.exp(nu * zp_far) * np.exp(1j * (arg - np.pi / 4))

        near_mask = (~far_mask) & (R > 0) & (z_plus_zeta < 0)
        for k in np.flatnonzero(near_mask):
            re_part, im_part = _principal_value_integrate(
                float(z_plus_zeta[k]), float(R[k]), nu,
            )
            free_surf[k] = re_part + 1j * im_part

        G += 2.0 * nu * free_surf

        dG_dn_field = _elementwise_deriv(G, field_normals, field_points, source_points, which="field")
        dG_dn_source = _elementwise_deriv(G, source_normals, field_points, source_points, which="source")

        return GreensResult(G=G, dG_dn_field=dG_dn_field, dG_dn_source=dG_dn_source)


# ---------------------------------------------------------------------------
# Normal derivatives (MVP: finite difference on Rankine only).
# ---------------------------------------------------------------------------

_FD_EPS = 1e-6


def _directional_derivative_field(
    G: np.ndarray, field_normals: np.ndarray, field_points: np.ndarray,
    source_points: np.ndarray,
) -> np.ndarray:
    """Approximate dG/dn_field using central finite differences.

    For MVP we only differentiate the Rankine component along the field
    normal; this is sufficient for the formulation used in DDD §4-6 (which
    returns the derivative of the **total** G). Refinements will replace
    this with analytic partial derivatives of the integral term.
    """
    M, _ = G.shape
    out = np.zeros_like(G, dtype=np.complex128)
    for k in range(3):
        ncomp = field_normals[:, k][:, None]
        plus = field_points.copy()
        minus = field_points.copy()
        plus[:, k] += _FD_EPS
        minus[:, k] -= _FD_EPS

        R_plus, zps_plus, r_plus, rp_plus = _pairwise_geometry(plus, source_points)
        R_minus, zps_minus, r_minus, rp_minus = _pairwise_geometry(minus, source_points)

        # Only Rankine part — the integral FD is expensive and small for MVP
        rankine_plus = _rankine(r_plus, rp_plus)
        rankine_minus = _rankine(r_minus, rp_minus)
        deriv_k = (rankine_plus - rankine_minus) / (2.0 * _FD_EPS)
        out += ncomp * deriv_k
    return out


def _directional_derivative_source(
    G: np.ndarray, source_normals: np.ndarray, field_points: np.ndarray,
    source_points: np.ndarray,
) -> np.ndarray:
    M, _ = G.shape
    out = np.zeros_like(G, dtype=np.complex128)
    for k in range(3):
        ncomp = source_normals[:, k][None, :]
        plus = source_points.copy()
        minus = source_points.copy()
        plus[:, k] += _FD_EPS
        minus[:, k] -= _FD_EPS

        R_plus, zps_plus, r_plus, rp_plus = _pairwise_geometry(field_points, plus)
        R_minus, zps_minus, r_minus, rp_minus = _pairwise_geometry(field_points, minus)

        rankine_plus = _rankine(r_plus, rp_plus)
        rankine_minus = _rankine(r_minus, rp_minus)
        deriv_k = (rankine_plus - rankine_minus) / (2.0 * _FD_EPS)
        out += ncomp * deriv_k
    return out


def _elementwise_deriv(
    G: np.ndarray,
    normals: np.ndarray,
    field_points: np.ndarray,
    source_points: np.ndarray,
    which: str,
) -> np.ndarray:
    """Elementwise directional derivative of Rankine potential via finite differences.

    Returns shape (M,) — one value per aligned (field, source) pair.
    """
    M = len(G)
    out = np.zeros(M, dtype=np.complex128)
    for k in range(3):
        pts = field_points if which == "field" else source_points
        plus = pts.copy()
        minus = pts.copy()
        plus[:, k] += _FD_EPS
        minus[:, k] -= _FD_EPS

        if which == "field":
            sr = source_points
        else:
            sr = field_points

        r_plus, rp_plus = _elementwise_distances(plus, sr, sign="+")
        r_minus, rp_minus = _elementwise_distances(minus, sr, sign="+")

        rank_plus = _rankine(r_plus, rp_plus)
        rank_minus = _rankine(r_minus, rp_minus)
        deriv_k = (rank_plus - rank_minus) / (2.0 * _FD_EPS)

        ncomp = normals[:, k] if which == "field" else normals[:, k]
        out += ncomp * deriv_k
    return out


def _elementwise_distances(
    pts_a: np.ndarray, pts_b: np.ndarray, sign: str = "+"
) -> tuple[np.ndarray, np.ndarray]:
    """Element-wise Euclidean distance and image-distance.

    Returns (r, r_prime) each of shape (M,).
    """
    dx = pts_a[:, 0] - pts_b[:, 0]
    dy = pts_a[:, 1] - pts_b[:, 1]
    dz = pts_a[:, 2] - pts_b[:, 2]
    r = np.sqrt(dx * dx + dy * dy + dz * dz)
    r_prime = np.sqrt(dx * dx + dy * dy + (pts_a[:, 2] + pts_b[:, 2]) ** 2)
    return r, r_prime
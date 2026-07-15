"""Hydrostatic restoring stiffness C_6×6 (DDD §5.3)."""

from __future__ import annotations

import numpy as np

from ..mesh import Mesh


def _waterline_panels(mesh: Mesh, tol: float = 1.0e-2) -> np.ndarray:
    """Return indices of panels whose centroid lies within ``tol`` of z=0."""
    return np.where(np.abs(mesh.centers[:, 2]) <= tol)[0]


def _displaced_volume_and_buoyancy_z(mesh: Mesh) -> tuple[float, float]:
    """Approximate displaced volume and z-coordinate of buoyancy centre.

    For a closed convex mesh this would integrate exactly. For an open
    wet-surface panel mesh (typical hydro BEM input), we use the prism
    approximation: each panel subtends a vertical prism down to z = 0,
    yielding a positive contribution to the submerged volume.
    """
    centers = mesh.centers
    areas = mesh.areas
    # Volume below each panel ≈ panel area * |z_center|
    z = centers[:, 2]
    vol_per_panel = -z * areas  # z<0 below water, so -z > 0
    vol_per_panel = np.clip(vol_per_panel, 0.0, None)
    V = float(vol_per_panel.sum())
    zb = float((centers[:, 2] * vol_per_panel).sum() / V) if V > 0 else 0.0
    return V, zb


def hydrostatic_stiffness(
    mesh: Mesh,
    cog: np.ndarray,
    rho: float,
    gravity: float,
    waterline_tolerance: float = 1.0e-2,
) -> np.ndarray:
    """Return 6×6 restoring stiffness matrix ``C`` (float64).

    Implements DDD §5.3. Non-zero entries for a single body:

        C_33 = ρ g A_WP
        C_34 = ρ g ∫_WL x dA
        C_35 = -ρ g ∫_WL y dA
        C_44 = ρ g (I_xx^WP + V * (z_B - z_G))
        C_55 = ρ g (I_yy^WP + V * (z_B - z_G))
        C_43 = C_34, C_53 = C_35
        C_45 = -ρ g ∫_WL x y dA
    """
    C = np.zeros((6, 6), dtype=np.float64)

    wl_idx = _waterline_panels(mesh, tol=waterline_tolerance)
    if wl_idx.size == 0:
        # Without waterline the vertical-restoring terms cannot be computed. We
        # don't raise — instead leave C zeros, and let downstream RAO show it.
        return C

    wcenters = mesh.centers[wl_idx]
    wareas = mesh.areas[wl_idx]
    A_wp = float(wareas.sum())
    x_wl = wcenters[:, 0]
    y_wl = wcenters[:, 1]

    # First moments of waterplane area about y = 0 and x = 0
    Sx_wp = float((x_wl * wareas).sum())  # ∫ x dA
    Sy_wp = float((y_wl * wareas).sum())  # ∫ y dA

    Ixx_wp = float((y_wl * y_wl * wareas).sum())
    Iyy_wp = float((x_wl * x_wl * wareas).sum())
    Ixy_wp = float((x_wl * y_wl * wareas).sum())

    V, zB = _displaced_volume_and_buoyancy_z(mesh)
    zG = float(cog[2])

    C[2, 2] = rho * gravity * A_wp                   # C33 (heave)
    C[2, 3] = -rho * gravity * Sy_wp                 # C34: heave-roll coupling
    C[2, 4] = rho * gravity * Sx_wp                  # C35: heave-pitch coupling
    C[3, 3] = rho * gravity * (Ixx_wp + V * (zB - zG))   # C44 (roll)
    C[4, 4] = rho * gravity * (Iyy_wp + V * (zB - zG))   # C55 (pitch)
    C[3, 4] = rho * gravity * (
        -Ixy_wp + V * (zG - zB) * 0.0  # cross term geometry-only for MVP
    )
    # In fact the canonical C_45 = -ρg Ixy^WP (Molin, Newman).
    C[3, 4] = -rho * gravity * Ixy_wp

    # Symmetrise into lower triangle
    C[3, 2] = C[2, 3]
    C[4, 2] = C[2, 4]
    C[4, 3] = C[3, 4]

    return C
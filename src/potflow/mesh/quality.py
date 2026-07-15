"""Panel mesh quality check (DDD §3.4).

This is a *report* — it never raises; the caller decides what to do.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .generator import Mesh


@dataclass(frozen=True)
class MeshQualityReport:
    """Per-mesh quality metrics."""

    n_panels: int
    min_area: float
    max_area: float
    max_aspect_ratio: float          # longest / shortest edge of each triangle
    max_warp: float                  # placeholder, 0.0 in MVP
    n_degenerate: int
    warnings: tuple[str, ...]


def check_mesh(mesh: Mesh) -> MeshQualityReport:
    """Compute quality metrics for ``mesh``.

    Currently only checks triangle area bounds and edge aspect ratio. More
    metrics (warp, normal consistency against neighbours, waterline leakage)
    will be added in the core release.
    """
    n = mesh.n_panels
    if n == 0:
        return MeshQualityReport(0, 0.0, 0.0, 0.0, 0.0, 0, ("empty mesh",))

    a = mesh.vertices[mesh.faces[:, 0]]
    b = mesh.vertices[mesh.faces[:, 1]]
    c = mesh.vertices[mesh.faces[:, 2]]
    e0 = np.linalg.norm(b - a, axis=1)
    e1 = np.linalg.norm(c - b, axis=1)
    e2 = np.linalg.norm(a - c, axis=1)
    edges = np.stack([e0, e1, e2], axis=1)
    min_edge = edges.min(axis=1)
    max_edge = edges.max(axis=1)
    # Guard against zero-length edges from degenerate input
    safe_min = np.where(min_edge > 0, min_edge, np.nan)
    aspect = max_edge / safe_min
    aspect = np.where(np.isfinite(aspect), aspect, np.inf)
    max_aspect = float(aspect.max())

    warnings: list[str] = []
    if max_aspect > 10.0:
        warnings.append(f"max aspect ratio = {max_aspect:.1f} (recommended < 10)")
    if mesh.areas.max() / max(mesh.areas.min(), 1e-30) > 100.0:
        warnings.append("area ratio > 100 (panels highly non-uniform)")

    return MeshQualityReport(
        n_panels=n,
        min_area=float(mesh.areas.min()),
        max_area=float(mesh.areas.max()),
        max_aspect_ratio=max_aspect,
        max_warp=0.0,
        n_degenerate=0,
        warnings=tuple(warnings),
    )


@dataclass(frozen=True)
class QualityDefaults:
    max_aspect_ratio: float = 10.0
    max_warp: float = 0.1
    n_degenerate: int = 0
    n_panels_min: int = 50


QUALITY_DEFAULTS = QualityDefaults()
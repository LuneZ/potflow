"""Wet-surface extraction — keep only submerged panels based on draft.

Implements DDD §3.2 ``extract_wet_surface``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import numpy as np

from ..errors import GeometryError
from .reader import RawGeometry


def extract_wet_surface(
    geometry: RawGeometry,
    draft: float,
    z_origin: float = 0.0,
    tolerance: float = 1e-3,
) -> RawGeometry:
    """Return a new :class:`RawGeometry` containing only submerged triangles.

    Strategy
    --------
    1. Compute the centroid of every triangle.
    2. Drop triangles whose centroid lies above the waterline
       (``z > waterline + tolerance``).
    3. Boundary triangles straddling the waterline are kept (no clipping in
       the MVP); the user is expected to provide an already-clipped mesh.

    Parameters
    ----------
    geometry : RawGeometry
        Full hull-surface triangulation in SI units (metres).
    draft : float
        Operating draft in metres, ``> 0``.
    z_origin : float, default 0.0
        Vertical coordinate of the undisturbed free surface (still water level).
    tolerance : float, default 1e-3
        Triangles whose centroid z is within ``tolerance`` of the waterline
        are kept (considered on the free surface).

    Raises
    ------
    GeometryError
        If ``draft <= 0`` or no triangles survive the cut.
    """
    if draft <= 0:
        raise GeometryError(f"draft must be > 0, got {draft}")
    if geometry.n_faces == 0:
        raise GeometryError("Cannot extract wet surface from empty geometry")

    waterline = z_origin

    tri_verts = geometry.vertices[geometry.faces]  # (F, 3, 3)
    centroids = tri_verts.mean(axis=1)              # (F, 3)

    keep_mask = centroids[:, 2] <= waterline + tolerance
    kept_faces = geometry.faces[keep_mask]
    if kept_faces.shape[0] == 0:
        raise GeometryError(
            f"No triangles retained below waterline z={waterline:.3f}; "
            f"check draft={draft} or geometry z-origin={z_origin}."
        )

    # Compact vertex list to referenced ones
    used = np.unique(kept_faces)
    remap = np.full(geometry.n_vertices, -1, dtype=np.int32)
    remap[used] = np.arange(used.shape[0], dtype=np.int32)
    new_faces = remap[kept_faces]
    new_verts = geometry.vertices[used]

    return RawGeometry(
        vertices=new_verts,
        faces=new_faces,
        metadata={**geometry.metadata, "draft": draft, "z_origin": z_origin},
    )
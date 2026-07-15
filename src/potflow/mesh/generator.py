"""Panel mesh — convert triangulated surface into a :class:`Mesh`.

Follows DDD §3.3. The output mesh is the input to every BEM kernel.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..errors import MeshError
from ..geom.reader import RawGeometry
from ..utils import EPSILON


@dataclass(frozen=True)
class Mesh:
    """Triangular panel mesh used by the BEM solver.

    All arrays are dense NumPy arrays with fixed dtypes:

    - ``vertices``  : (V, 3) float64 — referenced vertex coordinates, metres.
    - ``faces``     : (M, 3) int32   — triangle vertex indices.
    - ``normals``   : (M, 3) float64 — unit outward normals (toward fluid).
    - ``centers``   : (M, 3) float64 — triangle centroids.
    - ``areas``     : (M,)   float64 — triangle areas, ``> 0``.
    - ``body_ids``  : (M,)   int32   — owning body id (0 for single body).

    For MVP ``body_ids`` is all-zero; the multi-body code path will be added
    in the extension phase.
    """

    vertices: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    centers: np.ndarray
    areas: np.ndarray
    body_ids: np.ndarray

    def __post_init__(self) -> None:
        for name, expected_ndim in [
            ("vertices", 2), ("faces", 2), ("normals", 2),
            ("centers", 2), ("areas", 1), ("body_ids", 1),
        ]:
            arr = getattr(self, name)
            if arr.ndim != expected_ndim:
                raise MeshError(f"Mesh.{name} has ndim={arr.ndim}, expected {expected_ndim}")
        if self.vertices.dtype != np.float64:
            object.__setattr__(self, "vertices", self.vertices.astype(np.float64))
        if self.faces.dtype != np.int32:
            object.__setattr__(self, "faces", self.faces.astype(np.int32))
        if self.body_ids.dtype != np.int32:
            object.__setattr__(self, "body_ids", self.body_ids.astype(np.int32))
        for name in ("normals", "centers", "areas"):
            arr = getattr(self, name)
            if arr.dtype != np.float64:
                object.__setattr__(self, name, arr.astype(np.float64))

        if self.faces.shape[1] != 3:
            raise MeshError("Only triangular panels are supported in MVP")
        if self.normals.shape != (self.n_panels, 3):
            raise MeshError("normals shape inconsistent with faces")
        if self.centers.shape != (self.n_panels, 3):
            raise MeshError("centers shape inconsistent with faces")
        if self.areas.shape != (self.n_panels,):
            raise MeshError("areas shape inconsistent with faces")
        if (self.areas <= 0).any():
            raise MeshError("areas must all be > 0 (degenerate panels detected)")

    @property
    def n_panels(self) -> int:
        return int(self.faces.shape[0])

    @property
    def n_vertices(self) -> int:
        return int(self.vertices.shape[0])

    @property
    def n_bodies(self) -> int:
        return int(self.body_ids.max() + 1) if self.n_panels > 0 else 0


def panelize(geometry: RawGeometry, body_cog: tuple[float, float, float] = (0.0, 0.0, 0.0),
             body_id: int = 0, reorient: bool = True) -> Mesh:
    """Build a :class:`Mesh` from a :class:`RawGeometry`.

    Parameters
    ----------
    geometry : RawGeometry
        Triangulated wet surface.
    body_cog : (x, y, z) tuple
        Body centre of gravity; used to ensure outward-pointing normals.
    body_id : int
        Id assigned to every panel (multi-body is set per-panel later).
    reorient : bool
        Flip triangles whose computed normal points toward ``body_cog``
        (i.e. inward) instead of outward.

    Raises
    ------
    MeshError
        On zero-area panels or non-manifold connectivity.
    """
    if geometry.n_faces == 0:
        raise MeshError("Cannot panelize an empty RawGeometry")

    v = geometry.vertices
    f = geometry.faces
    a = v[f[:, 0]]
    b = v[f[:, 1]]
    c = v[f[:, 2]]

    # Cross product = unnormalised geometric normal.
    cross = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cross, axis=1)
    deg = area2 < EPSILON
    if deg.any():
        idx = np.where(deg)[0].tolist()
        raise MeshError(
            f"{deg.sum()} degenerate (zero-area) panels found at indices {idx[:5]}"
        )

    normals = cross / area2[:, None]
    centers = (a + b + c) / 3.0
    areas = area2 * 0.5

    if reorient:
        cog = np.asarray(body_cog, dtype=np.float64)
        outward = centers - cog
        # Normals should generally point away from body centre.
        # If dot(normal, outward) < 0 → outward is "into" body, flip.
        flip = np.einsum("ij,ij->i", normals, outward) < 0
        if flip.any():
            # Swap two vertex indices per triangle to flip orientation.
            f_flipped = f.copy()
            f_flipped[flip, 1] = f[flip, 2]
            f_flipped[flip, 2] = f[flip, 1]
            f = f_flipped
            normals[flip] *= -1.0

    body_ids = np.full(centers.shape[0], body_id, dtype=np.int32)

    return Mesh(
        vertices=v,
        faces=f,
        normals=normals,
        centers=centers,
        areas=areas,
        body_ids=body_ids,
    )
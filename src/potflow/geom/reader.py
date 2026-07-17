"""Geometry I/O — read STL/OBJ; expose a unified :class:`RawGeometry` container.

This module follows DDD §3.1. Only triangulated meshes are supported in MVP.
Quadrilateral-pair inputs are planned for a later iteration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..errors import GeometryError


@dataclass(frozen=True)
class RawGeometry:
    """Triangle mesh read from an external file.

    Attributes
    ----------
    vertices : ndarray, shape (V, 3), float64
        Unique vertex coordinates in metres.
    faces : ndarray, shape (F, 3), int32
        Indices into ``vertices`` of the three vertices of each triangle.
    metadata : dict
        Arbitrary metadata from the reader (file type, source CAD, etc.).
    """

    vertices: np.ndarray
    faces: np.ndarray
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        v, f = self.vertices, self.faces
        if v.ndim != 2 or v.shape[1] != 3:
            raise GeometryError(f"vertices must be (V, 3), got shape {v.shape}")
        if f.ndim != 2 or f.shape[1] != 3:
            raise GeometryError(f"faces must be (F, 3), got shape {f.shape}")
        if v.dtype != np.float64:
            object.__setattr__(self, "vertices", v.astype(np.float64))
        if f.dtype != np.int32:
            object.__setattr__(self, "faces", f.astype(np.int32))
        if not np.isfinite(v).all():
            raise GeometryError("vertices contain NaN or Inf")
        if (f < 0).any() or (f >= len(v)).any():
            raise GeometryError("face indices out of range")

    @property
    def n_vertices(self) -> int:
        return int(self.vertices.shape[0])

    @property
    def n_faces(self) -> int:
        return int(self.faces.shape[0])


# ---------------------------------------------------------------------------
# STL reader (ASCII + Binary auto-detect)
# ---------------------------------------------------------------------------


def read_stl(path: str | Path) -> RawGeometry:
    """Read an STL file (ASCII or binary) into a :class:`RawGeometry`.

    Auto-detects format by inspecting the first 5 bytes for ``"solid"`` plus a
    file-size heuristic. Triangulate facets are flattened.

    Raises
    ------
    GeometryError
        If the file is unreadable or contains degenerate facets.
    """
    p = Path(path)
    if not p.is_file():
        raise GeometryError(f"STL file not found: {p}")
    raw = p.read_bytes()
    if not raw:
        raise GeometryError(f"STL file is empty: {p}")

    is_ascii = _looks_like_ascii_stl(raw)
    if is_ascii:
        return _parse_ascii_stl(raw, str(p))
    return _parse_binary_stl(raw, str(p))


def _looks_like_ascii_stl(raw: bytes) -> bool:
    if not raw.startswith(b"solid"):
        return False
    # Even if header says "solid", some binary STL writes use "solid" prefix.
    # Heuristic: ASCII STL contains "facet normal" near the top.
    return b"facet normal" in raw[:512]


def _parse_ascii_stl(raw: bytes, source: str) -> RawGeometry:
    text = raw.decode("utf-8", errors="replace")
    verts: list[list[float]] = []
    faces: list[list[int]] = []
    index_map: dict[tuple[float, float, float], int] = {}
    cur_face: list[int] = []
    for line in text.splitlines():
        toks = line.strip().split()
        if not toks:
            continue
        head = toks[0].lower()
        if head == "vertex" and len(toks) >= 4:
            try:
                x, y, z = float(toks[1]), float(toks[2]), float(toks[3])
            except ValueError as exc:
                raise GeometryError(f"Bad vertex line in {source}: {line!r}") from exc
            key = (x, y, z)
            idx = index_map.get(key)
            if idx is None:
                idx = len(verts)
                index_map[key] = idx
                verts.append([x, y, z])
            cur_face.append(idx)
            if len(cur_face) == 3:
                faces.append(cur_face)
                cur_face = []
        elif head == "endfacet" and cur_face:
            if len(cur_face) != 3:
                raise GeometryError(
                    f"Facet in {source} did not have 3 vertices (got {len(cur_face)})"
                )
    if not faces:
        raise GeometryError(f"No facets parsed from ASCII STL: {source}")
    return RawGeometry(
        vertices=np.asarray(verts, dtype=np.float64),
        faces=np.asarray(faces, dtype=np.int32),
        metadata={"source": source, "format": "stl-ascii"},
    )


def _parse_binary_stl(raw: bytes, source: str) -> RawGeometry:
    # Header: 80 bytes; next 4 bytes = uint32 little-endian triangle count.
    if len(raw) < 84:
        raise GeometryError(f"Binary STL too short: {source}")
    n_tris = int.from_bytes(raw[80:84], "little", signed=False)
    expected = 84 + n_tris * 50
    if len(raw) < expected:
        raise GeometryError(
            f"Binary STL truncated: expected {expected} bytes, got {len(raw)} ({source})"
        )
    body = raw[84:84 + n_tris * 50]
    # Each 50-byte record:
    #   12 bytes normal (3 float32)   -- ignored, we recompute normals
    #   36 bytes 3 vertices (3 float32 each)
    #   2 bytes attribute
    dt = np.dtype(
        [
            ("normal", np.float32, (3,)),
            ("verts", np.float32, (3, 3)),
            ("attr", np.uint16),
        ]
    )
    arr = np.frombuffer(body, dtype=dt, count=n_tris)
    # arr["verts"] shape (n_tris, 3, 3) — 3 vertices, each (x,y,z)
    verts_raw = arr["verts"].astype(np.float64)
    # Deduplicate vertices within 1e-12 tolerance to build connectivity.
    index_map: dict[tuple[int, int, int], int] = {}
    verts: list[list[float]] = []
    faces: list[list[int]] = []
    scale = 1.0e12
    for tri in verts_raw:
        cur: list[int] = []
        for v in tri:
            key = (int(round(v[0] * scale)), int(round(v[1] * scale)), int(round(v[2] * scale)))
            idx = index_map.get(key)
            if idx is None:
                idx = len(verts)
                index_map[key] = idx
                verts.append([v[0], v[1], v[2]])
            cur.append(idx)
        faces.append(cur)
    return RawGeometry(
        vertices=np.asarray(verts, dtype=np.float64),
        faces=np.asarray(faces, dtype=np.int32),
        metadata={"source": source, "format": "stl-binary", "n_facets": n_tris},
    )


# ---------------------------------------------------------------------------
# OBJ reader (Wavefront subset)
# ---------------------------------------------------------------------------


def read_obj(path: str | Path) -> RawGeometry:
    """Read a Wavefront OBJ file (only ``v`` and ``f`` directives in MVP)."""
    p = Path(path)
    if not p.is_file():
        raise GeometryError(f"OBJ file not found: {p}")
    verts: list[list[float]] = []
    faces: list[list[int]] = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        toks = line.strip().split()
        if not toks:
            continue
        head = toks[0]
        if head == "v" and len(toks) >= 4:
            try:
                verts.append([float(toks[1]), float(toks[2]), float(toks[3])])
            except ValueError as exc:
                raise GeometryError(f"Bad v line in {p}: {line!r}") from exc
        elif head == "f":
            idx: list[int] = []
            for tok in toks[1:]:
                # OBJ indices are 1-based; support v/vt/vn slash format.
                raw_idx = tok.split("/")[0]
                try:
                    i = int(raw_idx)
                except ValueError as exc:
                    raise GeometryError(f"Bad f index in {p}: {tok!r}") from exc
                idx.append(i - 1)  # to 0-based
            # Triangulate polygons as a fan
            for k in range(1, len(idx) - 1):
                faces.append([idx[0], idx[k], idx[k + 1]])
    if not faces:
        raise GeometryError(f"No faces parsed from OBJ: {p}")
    return RawGeometry(
        vertices=np.asarray(verts, dtype=np.float64),
        faces=np.asarray(faces, dtype=np.int32),
        metadata={"source": str(p), "format": "obj"},
    )
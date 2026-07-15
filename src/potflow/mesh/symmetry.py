"""Symmetry helper — mirror a half-model about an x-z or y-z plane.

This is a placeholder for symmetry exploitation support, which is listed
as ``Should`` in the URD. The function is ready to be called by the user
in MVP, but the BEM core does not yet use the symmetry to halve the
matrix (that optimisation is planned for the core release).
"""

from __future__ import annotations

from typing import Literal

import numpy as np

from .generator import Mesh


def mirror_mesh(mesh: Mesh, plane: Literal["xz", "yz"] = "xz") -> Mesh:
    """Return a new :class:`Mesh` containing the input plus its mirror image.

    Parameters
    ----------
    mesh : Mesh
        Half-model mesh.
    plane : {"xz", "yz"}
        Mirror plane. ``"xz"`` mirrors ``y`` (port-starboard symmetry,
        typical ship case). ``"yz"`` mirrors ``x`` (bow-stern symmetry).

    Raises
    ------
    ValueError
        If ``plane`` is not recognised.
    """
    if plane not in ("xz", "yz"):
        raise ValueError(f"plane must be 'xz' or 'yz', got {plane!r}")

    sign = 1.0
    axis = 1 if plane == "xz" else 0

    # Mirror vertices
    new_verts = np.concatenate([mesh.vertices, mesh.vertices.copy()], axis=0)
    new_verts[mesh.n_vertices:, axis] *= -1.0

    # Mirror faces. For mirrored triangles, reverse winding so the geometric
    # normal keeps pointing the same way (outward).
    off = mesh.n_vertices
    mirrored_faces = mesh.faces[:, ::-1] + off

    new_faces = np.concatenate([mesh.faces, mirrored_faces], axis=0)
    new_normals = np.concatenate([mesh.normals, mesh.normals.copy()], axis=0)
    new_normals[mesh.n_panels:, axis] *= -1.0
    new_centers = np.concatenate([mesh.centers, mesh.centers.copy()], axis=0)
    new_centers[mesh.n_panels:, axis] *= -1.0
    new_areas = np.concatenate([mesh.areas, mesh.areas], axis=0)
    new_body_ids = np.concatenate([mesh.body_ids, mesh.body_ids], axis=0)

    return Mesh(
        vertices=new_verts,
        faces=new_faces,
        normals=new_normals,
        centers=new_centers,
        areas=new_areas,
        body_ids=new_body_ids,
    )
"""Smoke test: PotFlow imports & Green function reciprocity holds.

This test runs on a tiny 2-triangle "box" mesh at a single frequency to
verify the module wiring end-to-end. It is **not** a correctness test —
that requires the benchmark cases — but it does guard against the most
common regression source: import cycles and signature drift.
"""

from __future__ import annotations

import numpy as np
import pytest

import potflow
from potflow.core.greens import GreenParams, InfiniteDepthGreensFunction
from potflow.mesh.generator import Mesh, panelize
from potflow.geom.reader import RawGeometry, read_stl
from potflow.physics.rao import solve_motion


def _tiny_box_geometry() -> RawGeometry:
    """Return a 2-triangle submerged panel (very small panel)."""
    v = np.array([
        [-1.0, -1.0, -1.0],
        [ 1.0, -1.0, -1.0],
        [ 1.0,  1.0, -1.0],
        [-1.0,  1.0, -1.0],
    ], dtype=np.float64)
    f = np.array([[0, 1, 2],
                   [0, 2, 3]], dtype=np.int32)
    return RawGeometry(vertices=v, faces=f, metadata={"source": "test"})


def test_imports_and_version():
    assert potflow.__version__.startswith("0.1")
    assert potflow.__schema_version__ == "1.0"


def test_box_panelize_normals_outward():
    geo = _tiny_box_geometry()
    mesh = panelize(geo, body_cog=(0.0, 0.0, 0.0))
    # Expected normal of the bottom (-z) panel: (0, 0, -1)
    np.testing.assert_allclose(mesh.normals[:, 2], -1.0, atol=1e-10)
    assert mesh.n_panels == 2
    assert (mesh.areas > 0).all()


def test_green_reciprocity():
    gf = InfiniteDepthGreensFunction()
    field = np.array([[0.5, 0.0, -0.5], [1.0, 0.0, -0.5]])
    source = np.array([[-1.0, 0.0, -0.5]])
    normals_f = np.array([[0.0, 0.0, -1.0], [0.0, 0.0, -1.0]])
    normals_s = np.array([[0.0, 0.0, -1.0]])
    params = GreenParams(omega=1.0, gravity=9.81, water_depth="infinite")

    # Forward
    res_f = gf.evaluate(field, source, normals_f, normals_s, params).G
    # Reverse direction: G(source_i, field_j) == G(field_j, source_i)
    res_r = gf.evaluate(source, field, normals_s, normals_f, params).G

    # res_f shape (M=2, N=1); res_r shape (M=1, N=2)
    # We expect forward column k == reverse row 0 transposed
    np.testing.assert_allclose(res_f[:, 0], res_r[0, :], rtol=1e-6)


def test_green_finite_at_nonsingular_pair():
    """Green function value must be finite at non-coincident field-source points."""
    gf = InfiniteDepthGreensFunction()
    field = np.array([[2.0, 0.0, -0.5]])
    source = np.array([[0.0, 0.0, -0.5]])
    normals = np.zeros_like(field)
    params = GreenParams(omega=1.0, gravity=9.81, water_depth="infinite")
    res = gf.evaluate(field, source, normals, normals, params)
    assert np.isfinite(res.G).all(), f"Green value was non-finite: {res.G}"


def test_rao_solver_runs():
    """Smoke test: RAO solver runs with synthetic data."""
    M = np.eye(6) * 100.0
    A = np.eye(6) * 10.0
    B = np.eye(6) * 5.0
    C = np.diag([0.0, 0.0, 1000.0, 500.0, 500.0, 0.0])
    F = np.array([1.0, 0.0, 100.0, 0.0, 10.0, 0.0], dtype=complex)
    zeta = solve_motion(M, A, B, C, F, omega=1.0)
    assert zeta.shape == (6,)
    assert np.isfinite(zeta).all()


def test_sphere_binary_stl_read():
    """Read sphere.stl (binary STL) and verify basic mesh properties."""
    from pathlib import Path

    stl_path = Path(__file__).resolve().parent.parent.parent / "resources" / "sphere.stl"
    geo = read_stl(str(stl_path))
    assert geo.n_faces == 3968
    assert geo.n_vertices > 0
    assert geo.vertices.shape == (geo.n_vertices, 3)
    assert geo.faces.shape == (geo.n_faces, 3)
    assert np.isfinite(geo.vertices).all()
    assert (geo.faces >= 0).all()
    assert (geo.faces < geo.n_vertices).all()


def test_sphere_wet_surface_and_panelize():
    """Sphere: wet-surface extraction + panelize + mesh quality."""
    from pathlib import Path
    from potflow.geom.wetsurface import extract_wet_surface
    from potflow.mesh.quality import check_mesh

    stl_path = Path(__file__).resolve().parent.parent.parent / "resources" / "sphere.stl"
    raw = read_stl(str(stl_path))
    # Sphere centered at origin, radius 10 → waterline z=0 keeps ~half
    wet = extract_wet_surface(raw, draft=10.0)
    assert 1500 < wet.n_faces < 2500, f"unexpected wet face count: {wet.n_faces}"

    mesh = panelize(wet, body_cog=(0.0, 0.0, -5.0))
    assert mesh.n_panels == wet.n_faces
    assert (mesh.normals[:, 2] <= 0).all(), "normals for lower hemisphere should point down"
    assert (mesh.areas > 0).all()

    report = check_mesh(mesh)
    assert "empty mesh" not in report.warnings


def test_sphere_geometry_properties():
    """Verify sphere mesh geometry: radius, centroid, symmetry."""
    from pathlib import Path
    from potflow.geom.wetsurface import extract_wet_surface

    stl_path = Path(__file__).resolve().parent.parent.parent / "resources" / "sphere.stl"
    raw = read_stl(str(stl_path))

    # Full sphere: radius ~10, centered at origin
    all_verts = raw.vertices[raw.faces].reshape(-1, 3)
    radii = np.linalg.norm(all_verts, axis=1)
    assert 9.9 < radii.min() < 10.1, f"radius min={radii.min()}"
    assert 9.9 < radii.max() < 10.1, f"radius max={radii.max()}"
    assert abs(all_verts.mean(axis=0)).max() < 0.01, "center should be near origin"

    # Wet surface (hemisphere): normals on lower half point down
    wet = extract_wet_surface(raw, draft=10.0)
    # Verify all wet vertices are at z <= 0 (within waterline tolerance)
    wet_verts = wet.vertices[wet.faces].reshape(-1, 3)
    assert (wet_verts[:, 2] <= 1e-2).all(), "wet vertices should be at or below waterline"


def test_pipeline_runs_for_box():
    """Full pipeline on the 2-panel mesh — only sanity-check output shapes."""
    from potflow.case import (
        BodyProperties, CaseConfig, CaseMeta, ExecutionSpec,
        GeometryArtifact, GeometryParameters, GeometrySpec,
        MaterialSet, NumericalMethod, PhysicalProblem,
    )
    from potflow.case.pipeline import solve_frequency_domain
    from pathlib import Path

    # Generate a temporary STL file containing the same 2-triangle box.
    import tempfile, os
    tmpdir = Path(tempfile.mkdtemp(prefix="potflow-test-"))
    stl_path = tmpdir / "box.stl"
    _tiny_box_geometry.stl_path = stl_path

    # Generate ASCII STL programmatically.
    geo = _tiny_box_geometry()
    v, f = geo.vertices, geo.faces
    with stl_path.open("w") as sfh:
        sfh.write("solid potflow_test\n")
        for tri in f:
            a, b, c = v[tri[0]], v[tri[1]], v[tri[2]]
            n = np.cross(b - a, c - a)
            n = n / np.linalg.norm(n)
            sfh.write(f"  facet normal {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
            sfh.write("    outer loop\n")
            for p in (a, b, c):
                sfh.write(f"      vertex {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
            sfh.write("    endloop\n")
            sfh.write("  endfacet\n")
        sfh.write("endsolid potflow_test\n")

    case = CaseConfig(
        case_meta=CaseMeta(case_name="box_smoke"),
        physical_problem=PhysicalProblem(),
        geometry=GeometrySpec(
            source_type="stl",
            artifacts=(GeometryArtifact(name="box", path=stl_path, format="stl"),),
            parameters=GeometryParameters(draft=5.0),  # whole panel is below
        ),
        materials=MaterialSet(
            bodies=(BodyProperties(mass=1000.0, cog=(0.0, 0.0, 0.0), draft=5.0),),
        ),
        execution=ExecutionSpec(
            frequency_range=(0.5, 1.0, 2),
            wave_headings=(0.0, 90.0),
        ),
        numerical_method=NumericalMethod(),
    )
    hdb = solve_frequency_domain(case)
    assert hdb.frequencies.shape == (2,)
    assert hdb.headings.shape == (2,)
    assert hdb.rao.shape == (2, 2, 6)
    assert np.isfinite(hdb.rao).all()
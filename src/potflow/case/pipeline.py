"""End-to-end frequency-domain pipeline — DDD §9.1."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..core.greens import GreenParams, create_greens
from ..core.hdb import HydrodynamicDatabase
from ..core.influence import influence_matrix
from ..core.solver import factorize, solve_many
from ..geom.reader import read_obj, read_stl
from ..geom.wetsurface import extract_wet_surface
from ..mesh.generator import panelize
from ..mesh.quality import check_mesh
from ..physics.diffraction import (
    airy_wave_potential,
    excitation_force,
    solve_diffraction,
)
from ..physics.hydrostatics import hydrostatic_stiffness
from ..physics.rao import solve_motion
from ..physics.radiation import added_mass_damping, solve_radiation
from .config import CaseConfig
from .validator import validate


def solve_frequency_domain(case: CaseConfig) -> HydrodynamicDatabase:
    """Run a complete frequency-domain analysis and return a populated HDB."""

    issues = validate(case)
    errors = [i for i in issues if i.severity == "error"]
    if errors:
        raise ValueError(
            "Case validation failed:\n" +
            "\n".join(f"  [{i.severity.upper()}] {i.field_path}: {i.message}" for i in errors)
        )

    # ---------- 1. load & prepare the panel mesh ----------------------
    artifact = case.geometry.artifacts[0]
    path = Path(artifact.path)
    if artifact.format == "stl":
        raw = read_stl(path)
    elif artifact.format == "obj":
        raw = read_obj(path)
    else:
        raise NotImplementedError(f"Geometry format {artifact.format!r} not yet supported")

    body = case.materials.bodies[artifact.body_id]
    raw = extract_wet_surface(raw, draft=body.draft)
    mesh = panelize(raw, body_cog=body.cog, body_id=body.body_id)

    # Optional mesh quality report — informative only in MVP.
    _quality = check_mesh(mesh)

    # ---------- 2. select green & allocate result buffers ------------
    greens = create_greens(case.numerical_method.greens_function)
    rho = case.materials.fluid.density
    g = case.materials.fluid.gravity
    cog = np.asarray(body.cog, dtype=np.float64)

    fmin, fmax, n_count = case.execution.frequency_range
    omegas = np.linspace(fmin, fmax, n_count, dtype=np.float64)
    betas = np.asarray(case.execution.wave_headings, dtype=np.float64)
    depth = case.execution.water_depth
    Nw, Nb = n_count, betas.shape[0]

    A_all = np.zeros((Nw, 6, 6), dtype=np.float64)
    B_all = np.zeros((Nw, 6, 6), dtype=np.float64)
    F_all = np.zeros((Nw, Nb, 6), dtype=np.complex128)
    rao_all = np.zeros((Nw, Nb, 6), dtype=np.complex128)

    # ---------- 3. mass & hydrostatic -------------------------------------
    # The canonical 6×6 body mass matrix uses first three rows/cols for
    # translations and the last three for rotations about c.o.g.
    M = np.asarray(body.inertia_matrix, dtype=np.float64)

    C = hydrostatic_stiffness(mesh, cog, rho, g)

    # ---------- 4. main frequency loop -------------------------------
    for k, omega in enumerate(omegas):
        params = GreenParams(omega=omega, gravity=g, water_depth=depth)

        inf = influence_matrix(mesh, greens, params,
                                use_far_approx=True, parallel=False)
        fac = factorize(inf.D)

        phi_rad = solve_radiation(inf.S, fac, mesh, cog)         # (N, 6)
        A_k, B_k = added_mass_damping(phi_rad, mesh, cog, omega, rho)
        A_all[k] = A_k
        B_all[k] = B_k

        for j, beta in enumerate(betas):
            phi0 = airy_wave_potential(mesh, omega, float(beta), g, depth)
            phi7 = solve_diffraction(inf.S, fac, mesh, omega, float(beta), g, depth)
            F = excitation_force(phi_rad, phi0, phi7, mesh, cog, omega, rho)
            F_all[k, j] = F

        # RAO per heading after A/B at this omega are final
        for j, _ in enumerate(betas):
            rao_all[k, j] = solve_motion(M, A_all[k], B_all[k], C, F_all[k, j], omega)

    return HydrodynamicDatabase(
        case_name=case.case_meta.case_name,
        mesh=mesh,
        frequencies=omegas,
        headings=betas,
        gravity=g,
        water_depth=depth,
        added_mass=A_all,
        radiation_damping=B_all,
        hydrostatic_stiffness=C,
        mass_matrix=M,
        excitation_force=F_all,
        rao=rao_all,
        metadata={"panel_count": mesh.n_panels},
    )
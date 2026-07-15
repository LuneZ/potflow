"""CSV writers for RAO and added-mass tables (DDD §7.2)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..core.hdb import HydrodynamicDatabase


def write_rao_csv(path: str | Path, hdb: HydrodynamicDatabase) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        fh.write("omega,heading_deg,dof,magnitude,phase_deg,unit\n")
        units = ["m/m", "m/m", "m/m", "rad/rad", "rad/rad", "rad/rad"]
        for iw, omega in enumerate(hdb.frequencies):
            for ib, beta in enumerate(hdb.headings):
                for dof in range(6):
                    z = hdb.rao[iw, ib, dof]
                    fh.write(
                        f"{omega:.6e},{beta:.4f},{dof + 1},"
                        f"{abs(z):.6e},{np.degrees(np.angle(z)):.4f},{units[dof]}\n"
                    )


def write_added_mass_csv(path: str | Path, hdb: HydrodynamicDatabase) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    ndof = hdb.added_mass.shape[1]
    with p.open("w", encoding="utf-8") as fh:
        fh.write("omega,i,j,A_ij,unit\n")
        for iw, omega in enumerate(hdb.frequencies):
            A = hdb.added_mass[iw]
            for i in range(ndof):
                for j in range(ndof):
                    fh.write(f"{omega:.6e},{i + 1},{j + 1},{A[i, j]:.6e},kg\n")
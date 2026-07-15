"""HDB (HDF5) reader & writer — DDD §7.1, IDD §6."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import h5py
import numpy as np

from .. import __schema_version__, __version__
from ..core.hdb import HydrodynamicDatabase
from ..mesh import Mesh


SCHEMA_VERSION = __schema_version__


def write_hdb(path: str | Path, hdb: HydrodynamicDatabase) -> None:
    """Serialise ``hdb`` to HDF5 at ``path``. Atomic write via rename."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with h5py.File(tmp, "w") as f:
        f.attrs["schema_version"] = SCHEMA_VERSION
        f.attrs["case_name"] = hdb.case_name
        f.attrs["created_at"] = datetime.now().isoformat(timespec="seconds")
        f.attrs["solver_version"] = __version__
        f.attrs["analysis_type"] = "frequency_domain"
        f.attrs["gravity"] = hdb.gravity
        depth = hdb.water_depth
        if depth == "infinite":
            f.attrs["water_depth"] = "infinite"
        else:
            f.attrs["water_depth"] = float(depth)

        gmesh = f.create_group("mesh")
        for name in (
            "vertices",
            "faces",
            "normals",
            "centers",
            "areas",
            "body_ids",
        ):
            try:
                arr = getattr(hdb.mesh, name)
            except AttributeError:  # pragma: no cover - defensive
                continue
            gmesh.create_dataset(name, data=arr)
        gmesh.attrs["n_panels"] = hdb.mesh.n_panels
        gmesh.attrs["n_bodies"] = hdb.mesh.n_bodies

        f.create_dataset("frequencies", data=hdb.frequencies)
        f.create_dataset("wave_headings", data=hdb.headings)
        f.create_dataset("added_mass", data=hdb.added_mass)
        f.create_dataset("radiation_damping", data=hdb.radiation_damping)
        f.create_dataset("hydrostatic_stiffness", data=hdb.hydrostatic_stiffness)
        f.create_dataset("mass_matrix", data=hdb.mass_matrix)

        exc = f.create_group("excitation_force")
        exc.create_dataset("complex", data=hdb.excitation_force)
        exc.create_dataset("magnitude", data=np.abs(hdb.excitation_force))
        exc.create_dataset("phase_deg", data=np.degrees(np.angle(hdb.excitation_force)))

        rao = f.create_group("rao")
        rao.create_dataset("complex", data=hdb.rao)
        rao.create_dataset("magnitude", data=np.abs(hdb.rao))
        rao.create_dataset("phase_deg", data=np.degrees(np.angle(hdb.rao)))

        if hdb.drift_force is not None:
            f.create_dataset("drift_force/mean", data=hdb.drift_force)
    tmp.replace(p)


def read_hdb(path: str | Path) -> HydrodynamicDatabase:
    """Reconstruct a :class:`HydrodynamicDatabase` from HDF5."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    with h5py.File(p, "r") as f:
        schema = f.attrs.get("schema_version", "<1.0")
        if isinstance(schema, bytes):
            schema = schema.decode()
        case_name = f.attrs.get("case_name", "")
        if isinstance(case_name, bytes):
            case_name = case_name.decode()
        if isinstance(case_name, np.ndarray):
            case_name = str(case_name)
        gravity = float(f.attrs.get("gravity", 9.81))
        depth_attr = f.attrs.get("water_depth", "infinite")
        if isinstance(depth_attr, bytes):
            depth_attr = depth_attr.decode()
        if depth_attr == "infinite":
            depth = "infinite"
        else:
            depth = float(depth_attr)

        gmesh = f["mesh"]
        mesh = Mesh(
            vertices=gmesh["vertices"][:],
            faces=gmesh["faces"][:],
            normals=gmesh["normals"][:],
            centers=gmesh["centers"][:],
            areas=gmesh["areas"][:],
            body_ids=gmesh["body_ids"][:],
        )

        freqs = f["frequencies"][:]
        headings = f["wave_headings"][:]
        A = f["added_mass"][:]
        B = f["radiation_damping"][:]
        C = f["hydrostatic_stiffness"][:]
        M = f.get("mass_matrix")[:] if "mass_matrix" in f else np.zeros_like(C)
        F = f["excitation_force"]["complex"][:]
        rao = f["rao"]["complex"][:]
        drift = None
        if "drift_force" in f and "mean" in f["drift_force"]:
            drift = f["drift_force"]["mean"][:]

        return HydrodynamicDatabase(
            case_name=str(case_name),
            mesh=mesh,
            frequencies=freqs,
            headings=headings,
            gravity=gravity,
            water_depth=depth,
            added_mass=A,
            radiation_damping=B,
            hydrostatic_stiffness=C,
            mass_matrix=M,
            excitation_force=F,
            rao=rao,
            drift_force=drift,
            metadata={"schema_version": str(schema)},
        )
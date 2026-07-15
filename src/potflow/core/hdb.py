"""Hydrodynamic Database (HDB) — in-memory container.

I/O is in :mod:`potflow.io.hdb`; this module just defines the data type.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from ..mesh import Mesh


@dataclass
class HydrodynamicDatabase:
    """Container for all hydrodynamic coefficients of one case.

    Arrays are dense NumPy with fixed dtypes:

    - ``added_mass``          : (Nw, 6Nb, 6Nb) float64
    - ``radiation_damping``   : (Nw, 6Nb, 6Nb) float64
    - ``hydrostatic_stiffness``: (6Nb, 6Nb) float64
    - ``mass_matrix``         : (6Nb, 6Nb) float64
    - ``excitation_force``    : (Nw, Nb, 6Nb) complex128
    - ``rao``                 : (Nw, Nb, 6Nb) complex128
    - ``drift_force`` (opt.)  : (Nw, Nb, 6Nb) float64

    where ``Nw`` = number of frequencies, ``Nb`` = number of wave headings,
    ``6Nb`` = 6 DOF × number of bodies.
    """

    case_name: str
    mesh: Mesh
    frequencies: np.ndarray           # (Nw,) float64, rad/s
    headings: np.ndarray              # (Nb,) float64, degrees
    gravity: float
    water_depth: float | str          # "infinite" or positive float

    added_mass: np.ndarray
    radiation_damping: np.ndarray
    hydrostatic_stiffness: np.ndarray
    mass_matrix: np.ndarray
    excitation_force: np.ndarray
    rao: np.ndarray
    drift_force: Optional[np.ndarray] = None
    metadata: dict = field(default_factory=dict)

    @property
    def n_frequencies(self) -> int:
        return int(self.frequencies.shape[0])

    @property
    def n_headings(self) -> int:
        return int(self.headings.shape[0])

    @property
    def n_bodies(self) -> int:
        """Number of bodies = total DOF / 6."""
        total = self.added_mass.shape[1]
        return total // 6
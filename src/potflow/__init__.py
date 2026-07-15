"""PotFlow — Potential-flow hydrodynamic analysis for ship and offshore engineering.

PotFlow implements a frequency-domain 3D boundary-element-method (BEM) panel
solver based on potential-flow theory. It provides:

- Radiation / diffraction / hydrostatic restoring force calculations
- 6-DOF Response Amplitude Operators (RAO)
- Hydrodynamic Database (HDB) input/output (HDF5)
- Case configuration & pipeline orchestration

Public sub-packages
-------------------
- :mod:`potflow.case`      — case configuration & pipeline orchestration
- :mod:`potflow.geom`      — geometry reading & wet-surface extraction
- :mod:`potflow.mesh`      — panel mesh generation & quality checks
- :mod:`potflow.core`      — BEM numerical core (Green, influence, solver)
- :mod:`potflow.physics`   — physical problems (radiation, diffraction, RAO)
- :mod:`potflow.waves`     — incident waves & wave spectra
- :mod:`potflow.io`        — HDB / CSV / VTK I/O
- :mod:`potflow.errors`    — unified error registry
- :mod:`potflow.cli`       — command-line interface
"""

from __future__ import annotations

__version__ = "0.1.0.dev0"
__schema_version__ = "1.0"

__all__ = ["__version__", "__schema_version__"]
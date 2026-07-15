"""Airy incident-wave potential aliases.

The actual implementation lives in :mod:`potflow.physics.diffraction`; we
re-export it here for users who think of waves as a separate concept.
"""

from __future__ import annotations

from ..physics.diffraction import airy_wave_potential

__all__ = ["airy_wave_potential"]
"""Free-surface Green function (L1).

Implements the abstract :class:`GreenFunctionBase` plus an infinite-depth
concrete implementation. Finite-depth and user-pluggable greens live in
sibling modules.
"""

from __future__ import annotations

from .base import GreenFunctionBase, GreenParams, GreensResult, create_greens, register_greens
from .infinite import InfiniteDepthGreensFunction

__all__ = [
    "GreenFunctionBase",
    "GreenParams",
    "GreensResult",
    "InfiniteDepthGreensFunction",
    "create_greens",
    "register_greens",
]
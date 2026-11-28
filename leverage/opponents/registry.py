"""The list of available computer opponents.

To add an opponent: write a new module in this package with an
:class:`~leverage.opponents.base.Opponent` subclass, then add the class to
``OPPONENT_CLASSES`` below. The web UI and the match runner pick it up from
here automatically.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from leverage.opponents.advancer import AdvancerOpponent
from leverage.opponents.base import Opponent
from leverage.opponents.deep_search import DeepSearchOpponent
from leverage.opponents.invader import InvaderOpponent
from leverage.opponents.lookahead import LookaheadOpponent
from leverage.opponents.max_torque import MaxTorqueOpponent
from leverage.opponents.random_mover import RandomOpponent

OPPONENT_CLASSES: tuple[type[Opponent], ...] = (
    InvaderOpponent,
    DeepSearchOpponent,
    LookaheadOpponent,
    MaxTorqueOpponent,
    AdvancerOpponent,
    RandomOpponent,
)

OPPONENTS: Mapping[str, type[Opponent]] = MappingProxyType(
    {cls.key: cls for cls in OPPONENT_CLASSES}
)
"""Opponent classes keyed by their ``key``, in display order."""


def create_opponent(key: str, seed: int | None = None) -> Opponent:
    """Build the opponent registered under ``key``.

    Raises:
        KeyError: if no opponent has that key.
    """
    if key not in OPPONENTS:
        known = ", ".join(OPPONENTS)
        raise KeyError(f"unknown opponent {key!r} (choose from: {known})")
    return OPPONENTS[key](seed)


def describe_opponents() -> list[dict[str, str]]:
    """JSON-friendly ``[{"key", "name", "description"}, ...]`` for every opponent."""
    return [
        {"key": cls.key, "name": cls.name, "description": cls.description}
        for cls in OPPONENT_CLASSES
    ]

"""Invader: Deep Search that knows when to go for an invasion.

The rules give two ways to win: tip the opponent out, or move every one of
your remaining pieces into the opponent's safety zone while you have more
scoring pegs. Deep Search only notices an invasion when its search happens to
reach one, so in practice it never sets one up; games with a clear peg lead
still drift on to the turn limit.

Invader searches exactly like Deep Search but scores positions with one more
idea, switched on and off by the peg count:

* **Invasion progress.** For each player, every piece earns points for being
  close to the opponent's safety zone: ``MAX_DISTANCE - distance`` where
  distance is how many king-steps it is from the nearest square of that zone
  (0 once inside). Captured pieces earn nothing.
* **Only for the player ahead on pegs.** Invading only wins with more pegs,
  so a player's progress counts (``INVASION_WEIGHT`` per point) only while
  they lead. So when Invader is ahead it marches everything, stragglers
  included, toward the opponent's zone; when the opponent is ahead it works to
  keep the opponent's pieces away from its own zone; when level it plays
  exactly like Deep Search.

The switch is automatic: the moment the search sees a line where Invader
takes the lead, that line is also scored for invasion progress, so it
changes plan by itself as the peg count changes.

Like the torque, progress is updated move by move (one piece's change of
distance, minus any captured piece), so the cheap leaves stay cheap.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from leverage.game import Game
from leverage.geometry import COLS, ROWS, SAFETY_ZONES, Square, is_playable
from leverage.moves import LegalMove
from leverage.opponents.deep_search import DeepSearchOpponent, Features, SearchPosition
from leverage.opponents.scoring import score_for
from leverage.pieces import Player

INVASION_WEIGHT = 1.0
"""Score per point of invasion progress, for the player ahead on pegs."""


def _distances_to_zone(player: Player) -> dict[Square, int]:
    """King-step distance from every playable square to ``player``'s target zone."""
    target = SAFETY_ZONES[player.opponent]
    return {
        square: min(max(abs(square.row - z.row), abs(square.col - z.col)) for z in target)
        for square in (Square(r, c) for r in range(ROWS) for c in range(COLS))
        if is_playable(square)
    }


DISTANCE: Final[Mapping[Player, Mapping[Square, int]]] = MappingProxyType(
    {player: MappingProxyType(_distances_to_zone(player)) for player in Player}
)
"""``DISTANCE[player][square]``: how far a piece of ``player`` on ``square`` is from invading."""

MAX_DISTANCE: Final = max(max(table.values()) for table in DISTANCE.values())
"""The largest such distance on the board."""


def closeness(player: Player, square: Square) -> int:
    """Invasion progress of one ``player`` piece on ``square`` (higher = closer)."""
    return MAX_DISTANCE - DISTANCE[player][square]


class InvaderOpponent(DeepSearchOpponent):
    """Deep Search plus invasion progress for whoever leads on pegs."""

    key = "invader"
    name = "Invader"
    description = "Deep Search that marches into the opponent's zone when ahead on pegs."

    def _root_features(self, game: Game) -> Features:
        """Each player's total invasion progress in the starting position."""
        progress = dict.fromkeys(Player, 0.0)
        for square, piece in game.board.pieces():
            progress[piece.player] += closeness(piece.player, square)
        return progress

    def _features_after(self, node: SearchPosition, legal: LegalMove) -> Features:
        """Progress after ``legal``: the mover's change, minus any captured pieces."""
        mover = node.to_move
        progress = dict(node.features)
        progress[mover] += closeness(mover, legal.move.destination) - closeness(
            mover, legal.move.origin
        )
        for square in legal.captures:  # always the opponent's pieces
            progress[mover.opponent] -= closeness(mover.opponent, square)
        return progress

    def _evaluate(
        self, player: Player, pegs: dict[Player, int], settled_torque: float, features: Features
    ) -> float:
        """Deep Search's score plus invasion progress for whoever is ahead on pegs."""

        def invasion_bonus(side: Player) -> float:
            ahead = pegs[side] > pegs[side.opponent]
            return INVASION_WEIGHT * features[side] if ahead else 0.0

        return (
            score_for(player, pegs, settled_torque)
            + invasion_bonus(player)
            - invasion_bonus(player.opponent)
        )

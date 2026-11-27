"""Small helpers shared by the opponents: previewing moves and picking the best.

Nothing here looks further ahead than the move being considered.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence

from leverage.balance import torque
from leverage.game import Game
from leverage.geometry import lever_arm
from leverage.moves import LegalMove, apply_path
from leverage.pieces import Player


def downhill_sign(player: Player) -> int:
    """+1 if ``player`` wants positive torque, -1 if it wants negative torque.

    Positive torque pushes ORANGE's side (the right) down, which is what BLUE
    wants; ORANGE wants the opposite.
    """
    return 1 if player is Player.BLUE else -1


def torque_after(game: Game, legal: LegalMove) -> float:
    """Torque on the board right after ``legal`` is played, captures included.

    This is measured *before* the losing side gives up scoring pegs, so a
    bigger value means a harder tip and more pegs lost by the opponent.
    """
    board = game.board  # already a copy
    apply_path(board, game.current_player, legal.move)
    return torque(board, game.config)


def forward_distance(player: Player, legal: LegalMove) -> int:
    """How many columns ``legal`` carries its piece toward the opponent's side."""
    columns_moved = lever_arm(legal.move.destination.col) - lever_arm(legal.move.origin.col)
    return downhill_sign(player) * columns_moved


def best_moves(
    candidates: Sequence[LegalMove], score: Callable[[LegalMove], float]
) -> list[LegalMove]:
    """All candidates that share the highest ``score``."""
    scored = [(score(legal), legal) for legal in candidates]
    top = max(value for value, _ in scored)
    return [legal for value, legal in scored if value == top]


def pick_best(
    candidates: Sequence[LegalMove], score: Callable[[LegalMove], float], rng: random.Random
) -> LegalMove:
    """The highest-scoring candidate, breaking ties at random with ``rng``."""
    return rng.choice(best_moves(candidates, score))

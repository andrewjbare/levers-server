"""Small helpers shared by the opponents: previewing moves and picking the best.

Nothing here looks further ahead than the move being considered.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence

from leverage.balance import torque
from leverage.board import Board
from leverage.config import GameConfig
from leverage.game import Game
from leverage.geometry import lever_arm
from leverage.moves import LegalMove, apply_path
from leverage.pieces import Player

WIN = 1_000_000.0
"""Score of a won game (a lost game scores minus this)."""

PEG_VALUE = 10.0
"""Score of one scoring peg of advantage. Must exceed the largest settled torque."""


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


def torque_change(board: Board, legal: LegalMove, config: GameConfig) -> float:
    """How much ``legal`` changes the torque, worked out without playing it.

    Torque is weight x lever arm summed over the pieces, so a move changes it
    by the moving piece's weight times how far its lever arm moves, minus
    each captured piece's contribution. Pegs are not included (they only
    change when the board settles afterwards).
    """
    mover = board.piece_at(legal.move.origin)
    assert mover is not None, "a legal move always starts on a piece"
    shift = lever_arm(legal.move.destination.col) - lever_arm(legal.move.origin.col)
    change = config.weight_of(mover.size) * shift
    for square in legal.captures:
        captured = board.piece_at(square)
        assert captured is not None, "a capture always removes a piece"
        change -= config.weight_of(captured.size) * lever_arm(square.col)
    return change


def score_for(player: Player, pegs: dict[Player, int], settled_torque: float) -> float:
    """Score of a settled, unfinished position for ``player``.

    Each scoring peg ahead is worth ``PEG_VALUE``; on top of that, the torque
    pushing the opponent's side down (at most the tolerance once settled).
    """
    pegs_ahead = pegs[player] - pegs[player.opponent]
    return PEG_VALUE * pegs_ahead + downhill_sign(player) * settled_torque


def forward_distance(player: Player, legal: LegalMove) -> int:
    """How many columns ``legal`` carries its piece toward the opponent's side."""
    columns_moved = legal.move.destination.col - legal.move.origin.col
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

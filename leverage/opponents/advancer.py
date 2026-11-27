"""Advancer: always move a piece as far toward the opponent as possible.

How it chooses:

1. For every legal move, count how many columns it carries the moving piece
   toward the opponent's end of the board (moving backwards counts negative).
2. Keep the move that goes furthest forward.
3. If several moves tie, prefer the one moving the heaviest piece (more
   weight on the far side pushes the board down harder), then pick at random.

Unlike Max Torque it ignores captures and the exact weights on the board; it
simply marches forward.
"""

from __future__ import annotations

from leverage.game import Game
from leverage.moves import LegalMove, Move
from leverage.opponents.base import Opponent
from leverage.opponents.scoring import best_moves, forward_distance


class AdvancerOpponent(Opponent):
    """Greedy: move a piece as many columns forward as possible."""

    key = "advancer"
    name = "Advancer"
    description = "Moves a piece as far toward its opponent as it can, heaviest first."

    def choose_move(self, game: Game) -> Move:
        """Return the move that travels furthest forward."""
        player = game.current_player
        board = game.board

        def columns_forward(legal: LegalMove) -> float:
            return forward_distance(player, legal)

        def weight_moved(legal: LegalMove) -> float:
            piece = board.piece_at(legal.move.origin)
            assert piece is not None, "a legal move always starts on a piece"
            return game.config.weight_of(piece.size)

        furthest = best_moves(game.legal_move_outcomes(), columns_forward)
        heaviest = best_moves(furthest, weight_moved)
        return self.rng.choice(heaviest).move

"""Max Torque: always make the move that tips the board hardest toward the opponent.

How it chooses:

1. For every legal move, imagine playing it (including any captures) and
   measure the torque on the board before any pegs are removed.
2. Keep the move that leaves the most torque pushing the opponent's side
   down. Blue wants the torque as positive as possible, Orange as negative.
3. If several moves tie, pick one of them at random.

It looks no further ahead than its own move, so it never considers how the
opponent will reply.
"""

from __future__ import annotations

from leverage.game import Game
from leverage.moves import LegalMove, Move
from leverage.opponents.base import Opponent
from leverage.opponents.scoring import downhill_sign, pick_best, torque_after


class MaxTorqueOpponent(Opponent):
    """Greedy: maximise torque toward the opponent after this one move."""

    key = "max_torque"
    name = "Max Torque"
    description = "Plays the move that tips the board hardest toward its opponent."

    def choose_move(self, game: Game) -> Move:
        """Return the legal move with the most torque in our favour."""
        sign = downhill_sign(game.current_player)

        def torque_in_our_favour(legal: LegalMove) -> float:
            return sign * torque_after(game, legal)

        return pick_best(game.legal_move_outcomes(), torque_in_our_favour, self.rng).move

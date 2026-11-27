"""Random: play any legal move, chosen uniformly at random.

How it chooses: it lists every legal move and picks one at random. It is the
weakest possible opponent and a useful baseline: any real strategy should
beat it almost every time.
"""

from __future__ import annotations

from leverage.game import Game
from leverage.moves import Move
from leverage.opponents.base import Opponent


class RandomOpponent(Opponent):
    """Picks a legal move uniformly at random."""

    key = "random"
    name = "Random"
    description = "Plays a random legal move."

    def choose_move(self, game: Game) -> Move:
        """Return a random legal move."""
        return self.rng.choice(game.legal_moves())

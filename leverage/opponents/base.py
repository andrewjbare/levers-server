"""The interface every computer opponent implements.

A computer opponent looks at a game and picks one of the current player's
legal moves. It never changes the game itself: the caller applies the move.
That keeps opponents interchangeable, so the same opponent can play Blue or
Orange, face a human in the browser, or face another opponent in a match.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import ClassVar

from leverage.game import Game
from leverage.moves import Move


class Opponent(ABC):
    """A computer player that chooses moves.

    Subclasses set the three class attributes and implement
    :meth:`choose_move`. Randomness (for example breaking ties between equally
    good moves) must come from ``self.rng`` so a seeded opponent always plays
    the same way.
    """

    key: ClassVar[str]
    """Short identifier used on the command line and in the web UI."""

    name: ClassVar[str]
    """Human-readable name."""

    description: ClassVar[str]
    """One sentence explaining how the opponent picks its move."""

    def __init__(self, seed: int | None = None) -> None:
        """Create the opponent; ``seed`` makes its random choices repeatable."""
        self.rng = random.Random(seed)

    @abstractmethod
    def choose_move(self, game: Game) -> Move:
        """Return one of ``game.legal_moves()`` for ``game.current_player``.

        Only called while the game is not over and the current player has at
        least one legal move.
        """

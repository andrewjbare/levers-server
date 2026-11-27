"""A game together with every earlier position, for undo and replay.

Each call to :meth:`Timeline.play` stores a copy of the game after the move,
so position 0 is the start and position ``n`` is the game after ``n`` moves
(a "ply": one player's move, including any pass it forces). Undo simply
drops the latest position; replay reads any stored position without
changing anything.
"""

from __future__ import annotations

from leverage.game import Game, MoveResult
from leverage.moves import Move


class Timeline:
    """Every position of one game, oldest first."""

    def __init__(self, game: Game) -> None:
        """Start a timeline whose first position is ``game``."""
        self._positions: list[Game] = [game.copy()]

    @property
    def current(self) -> Game:
        """The latest position. Change it only through :meth:`play`."""
        return self._positions[-1]

    @property
    def plies(self) -> int:
        """How many moves have been played (0 at the start)."""
        return len(self._positions) - 1

    def play(self, move: Move) -> MoveResult:
        """Play ``move`` on a copy of the latest position and keep the result.

        Raises :class:`~leverage.errors.IllegalMoveError` (and stores nothing)
        if the move is illegal.
        """
        game = self.current.copy()
        result = game.apply_move(move)
        self._positions.append(game)
        return result

    def undo(self) -> None:
        """Take back the latest move.

        Raises:
            IndexError: if no move has been played yet.
        """
        if self.plies == 0:
            raise IndexError("there is no move to undo")
        self._positions.pop()

    def position(self, ply: int) -> Game:
        """A copy of the game after ``ply`` moves (0 = the start).

        Raises:
            IndexError: if ``ply`` is outside ``0 .. plies``.
        """
        if not 0 <= ply <= self.plies:
            raise IndexError(f"ply must be between 0 and {self.plies}, got {ply}")
        return self._positions[ply].copy()

    def history_lengths(self) -> list[int]:
        """Number of recorded half-moves at each position.

        Usually equal to the ply, but a move that forces the opponent to pass
        records two half-moves. A move list uses this to find which position
        each entry belongs to.
        """
        return [len(game.history) for game in self._positions]

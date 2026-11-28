"""Levers: the 1983 two-player seesaw strategy board game.

The public API (see docs/DESIGN.md) is re-exported here::

    from levers import Game, GameConfig, Move, Square, IllegalMoveError

The engine has no user interface and no dependencies outside the standard
library.
"""

from levers.config import GameConfig
from levers.errors import IllegalMoveError
from levers.game import Game, MoveResult
from levers.geometry import Square
from levers.moves import Move
from levers.pieces import PieceSize, Player

__all__ = [
    "Game",
    "GameConfig",
    "IllegalMoveError",
    "Move",
    "MoveResult",
    "PieceSize",
    "Player",
    "Square",
]

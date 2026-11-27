"""Leverage: the 1983 two-player seesaw strategy board game.

The public API (see docs/DESIGN.md) is re-exported here::

    from leverage import Game, GameConfig, Move, Square, IllegalMoveError

The engine has no user interface and no dependencies outside the standard
library.
"""

from leverage.config import GameConfig
from leverage.errors import IllegalMoveError
from leverage.game import Game, MoveResult
from leverage.geometry import Square
from leverage.moves import Move
from leverage.pieces import PieceSize, Player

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

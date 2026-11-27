"""Small builders that make custom test positions easy to read."""

from leverage.board import Board
from leverage.config import GameConfig
from leverage.game import Game
from leverage.geometry import Square
from leverage.moves import Move
from leverage.pieces import Piece, PieceSize, Player

BLUE = Player.BLUE
ORANGE = Player.ORANGE
SMALL = PieceSize.SMALL
MEDIUM = PieceSize.MEDIUM
LARGE = PieceSize.LARGE

type Placement = tuple[int, int, Player, PieceSize]
"""``(row, col, player, size)`` for one piece in a custom position."""


def board_with(*placements: Placement, blue_pegs: int = 9, orange_pegs: int = 9) -> Board:
    """A board holding exactly the given pieces (ids in argument order)."""
    board = Board(pegs={BLUE: blue_pegs, ORANGE: orange_pegs})
    for piece_id, (row, col, player, size) in enumerate(placements):
        board.place(Square(row, col), Piece(piece_id, player, size))
    return board


def game_with(
    *placements: Placement,
    blue_pegs: int = 9,
    orange_pegs: int = 9,
    to_move: Player = BLUE,
    tolerance: float | None = None,
) -> Game:
    """A game starting from a custom position."""
    config = GameConfig() if tolerance is None else GameConfig(tolerance=tolerance)
    board = board_with(*placements, blue_pegs=blue_pegs, orange_pegs=orange_pegs)
    return Game(config, board=board, current_player=to_move)


def path(*squares: tuple[int, int]) -> Move:
    """A move through the given ``(row, col)`` squares."""
    return Move(tuple(Square(row, col) for row, col in squares))

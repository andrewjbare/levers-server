"""The board container and the initial position."""

from collections import Counter

import pytest

from leverage.balance import Tilt, tilt, torque
from leverage.board import Board
from leverage.config import GameConfig
from leverage.geometry import Square
from leverage.pieces import Piece, PieceSize, Player


def test_initial_position_counts() -> None:
    board = Board.initial()
    for player in Player:
        sizes = Counter(piece.size for _, piece in board.pieces_of(player))
        assert sizes == {PieceSize.LARGE: 3, PieceSize.MEDIUM: 5, PieceSize.SMALL: 7}
        assert board.pegs(player) == 9
    ids = [piece.id for _, piece in board.pieces()]
    assert sorted(ids) == list(range(30))


def test_initial_position_ids_follow_contract_example() -> None:
    board = Board.initial()
    assert board.piece_at(Square(3, 1)) == Piece(0, Player.BLUE, PieceSize.LARGE)


def test_initial_position_is_level() -> None:
    board = Board.initial()
    assert torque(board, GameConfig()) == 0.0
    assert tilt(board, GameConfig()) is Tilt.LEVEL


def test_copy_is_independent() -> None:
    board = Board.initial()
    clone = board.copy()
    clone.move_piece(Square(4, 3), Square(4, 4))
    clone.remove_peg(Player.BLUE)
    assert board.piece_at(Square(4, 3)) is not None
    assert board.is_empty(Square(4, 4))
    assert board.pegs(Player.BLUE) == 9


def test_cannot_place_in_peg_column_or_on_occupied_square() -> None:
    board = Board.initial()
    with pytest.raises(ValueError, match="playable"):
        board.place(Square(0, 0), Piece(99, Player.BLUE, PieceSize.SMALL))
    with pytest.raises(ValueError, match="occupied"):
        board.place(Square(4, 3), Piece(99, Player.BLUE, PieceSize.SMALL))


def test_cannot_remove_missing_peg() -> None:
    board = Board(pegs={Player.BLUE: 0})
    with pytest.raises(ValueError, match="no pegs"):
        board.remove_peg(Player.BLUE)

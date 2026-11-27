"""Square names and move notation."""

import pytest

from leverage.geometry import Square, parse_square_name, square_name
from leverage.notation import move_notation
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, game_with, path


def test_square_names_follow_chess_with_blue_as_white() -> None:
    assert square_name(Square(0, 1)) == "A1"  # Blue's near-left corner
    assert square_name(Square(8, 1)) == "I1"
    assert square_name(Square(2, 11)) == "C11"
    assert square_name(Square(8, 13)) == "I13"  # Orange's near-left corner
    assert str(Square(4, 3)) == "E3"


def test_peg_columns_have_no_name() -> None:
    with pytest.raises(ValueError, match="no name"):
        square_name(Square(4, 0))
    assert str(Square(4, 14)) == "(4,14)"


@pytest.mark.parametrize("name", ["A1", "c11", "I13"])
def test_parse_round_trips(name: str) -> None:
    assert square_name(parse_square_name(name)) == name.upper()


@pytest.mark.parametrize("bad", ["", "J1", "A0", "A14", "AA", "5"])
def test_parse_rejects_bad_names(bad: str) -> None:
    with pytest.raises(ValueError, match="square"):
        parse_square_name(bad)


def test_notation_marks_captured_hops_pegs_and_game_end() -> None:
    move = path((2, 11), (0, 9), (0, 7), (2, 5))
    notation = move_notation(move, [Square(0, 8)], [BLUE], game_over=False)
    assert notation == "C11 A9 xA7 C5 B"
    assert move_notation(path((2, 3), (2, 4)), [], [ORANGE, ORANGE], True) == "C3 C4 OO#"


def test_game_records_each_half_move() -> None:
    game = game_with(
        (4, 6, BLUE, MEDIUM), (4, 7, ORANGE, MEDIUM), (8, 8, ORANGE, SMALL), tolerance=100.0
    )
    game.apply_move(path((4, 6), (4, 8)))
    game.apply_move(path((8, 8), (8, 9)))
    assert game.to_dict()["history"] == [
        {"player": "blue", "notation": "E6 xE8"},
        {"player": "orange", "notation": "I8 I9"},
    ]


def test_tilt_and_game_end_in_notation() -> None:
    # Blue's large steps outward, tipping Blue down with no pegs left.
    game = game_with((4, 4, BLUE, LARGE), (8, 7, ORANGE, SMALL), blue_pegs=0, orange_pegs=0)
    game.apply_move(path((4, 4), (4, 3)))
    assert game.history[-1] == (BLUE, "E4 E3 B#")

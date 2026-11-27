"""Board geometry, safety zones and the starting layout."""

from leverage.geometry import (
    COLS,
    DIRECTIONS,
    PEG_COLUMN,
    ROWS,
    SAFETY_ZONES,
    Square,
    in_any_safety_zone,
    is_playable,
    lever_arm,
    mirror,
    starting_layout,
)
from leverage.pieces import PieceSize, Player


def test_board_dimensions_and_lever_arm() -> None:
    assert (ROWS, COLS) == (9, 14)  # 12 playable ranks plus two peg columns
    assert lever_arm(0) == -6.5
    assert lever_arm(6) == -0.5  # the fulcrum sits between columns 6 and 7
    assert lever_arm(7) == 0.5
    assert lever_arm(13) == 6.5


def test_peg_columns_are_not_playable() -> None:
    assert PEG_COLUMN == {Player.BLUE: 0, Player.ORANGE: 13}
    for row in range(ROWS):
        assert not is_playable(Square(row, 0))
        assert not is_playable(Square(row, 13))
        assert is_playable(Square(row, 1))
        assert is_playable(Square(row, 12))
    assert not is_playable(Square(-1, 5))
    assert not is_playable(Square(9, 5))


def test_eight_directions() -> None:
    assert len(DIRECTIONS) == 8
    assert (0, 0) not in DIRECTIONS
    assert len(set(DIRECTIONS)) == 8


def test_safety_zones_have_15_squares_and_mirror_each_other() -> None:
    blue, orange = SAFETY_ZONES[Player.BLUE], SAFETY_ZONES[Player.ORANGE]
    assert len(blue) == len(orange) == 15
    assert {mirror(sq) for sq in blue} == orange
    assert not blue & orange
    assert Square(1, 3) in blue
    assert Square(1, 10) in orange
    assert in_any_safety_zone(Square(4, 11))
    assert not in_any_safety_zone(Square(4, 7))


def test_starting_layout_fills_own_safety_zone() -> None:
    for player in Player:
        layout = starting_layout(player)
        assert {sq for sq, _ in layout} == SAFETY_ZONES[player]
        sizes = [size for _, size in layout]
        assert sizes.count(PieceSize.LARGE) == 3
        assert sizes.count(PieceSize.MEDIUM) == 5
        assert sizes.count(PieceSize.SMALL) == 7


def test_orange_layout_is_blue_mirrored() -> None:
    blue = starting_layout(Player.BLUE)
    orange = starting_layout(Player.ORANGE)
    assert [(mirror(sq), size) for sq, size in blue] == orange

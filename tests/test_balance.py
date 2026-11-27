"""Torque, tilt and peg removal."""

from leverage.balance import Tilt, classify_tilt, resolve_tilt, tilt, torque
from leverage.config import GameConfig
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, board_with

DEFAULT = GameConfig()


def test_torque_sums_weight_times_lever_arm() -> None:
    board = board_with((0, 1, BLUE, LARGE), (0, 10, ORANGE, MEDIUM), blue_pegs=3, orange_pegs=1)
    # large 2.0 * -5.5, medium 1.5 * +3.5, pegs 1.0 * (3 * -6.5 + 1 * 6.5)
    assert torque(board, DEFAULT) == -11 + 5.25 - 13


def test_classify_tilt_uses_inclusive_tolerance() -> None:
    assert classify_tilt(7.0, 7.0) is Tilt.LEVEL
    assert classify_tilt(-7.0, 7.0) is Tilt.LEVEL
    assert classify_tilt(-7.5, 7.0) is Tilt.BLUE
    assert classify_tilt(7.5, 7.0) is Tilt.ORANGE
    assert Tilt.BLUE.down_player is BLUE
    assert Tilt.LEVEL.down_player is None


def test_level_board_loses_no_pegs() -> None:
    board = board_with((4, 6, BLUE, SMALL))
    assert resolve_tilt(board, DEFAULT).pegs_removed == ()
    assert board.pegs(BLUE) == 9


def test_low_side_removes_pegs_one_at_a_time_until_level() -> None:
    # Blue pieces add -27 torque; each Blue peg removed adds +6.5.
    board = board_with((0, 1, BLUE, LARGE), (1, 1, BLUE, LARGE), (2, 4, BLUE, LARGE))
    assert torque(board, DEFAULT) == -27
    resolution = resolve_tilt(board, DEFAULT)
    assert resolution.pegs_removed == (BLUE,) * 4
    assert resolution.tipped_out is None
    assert board.pegs(BLUE) == 5
    assert torque(board, DEFAULT) == -1
    assert tilt(board, DEFAULT) is Tilt.LEVEL


def test_default_tolerance_never_overshoots() -> None:
    # Pile ever more weight on Blue's side: only Blue pays, and the board
    # settles on Blue's side of level (one peg is worth less than the tolerance).
    blue_squares = [(row, col) for col in range(1, 7) for row in range(9)]
    for count in range(1, 20):
        board = board_with(*[(row, col, BLUE, LARGE) for row, col in blue_squares[:count]])
        resolution = resolve_tilt(board, DEFAULT)
        assert set(resolution.pegs_removed) <= {BLUE}
        if resolution.tipped_out is None:
            assert -DEFAULT.tolerance <= torque(board, DEFAULT) <= 0


def test_custom_tolerance_changes_sensitivity() -> None:
    board = board_with((0, 1, BLUE, LARGE))  # torque -11
    assert tilt(board, GameConfig(tolerance=11.0)) is Tilt.LEVEL
    assert tilt(board, GameConfig(tolerance=10.9)) is Tilt.BLUE
    resolution = resolve_tilt(board.copy(), GameConfig(tolerance=11.0))
    assert resolution.pegs_removed == ()


def test_minimum_tolerance_never_overshoots() -> None:
    # At the minimum tolerance a removal can land exactly on the far edge of
    # level, but never past it onto the other side.
    config = GameConfig(tolerance=3.5)
    for col in range(1, 7):
        board = board_with((0, col, BLUE, LARGE), (8, 4, BLUE, SMALL))
        resolution = resolve_tilt(board, config)
        assert ORANGE not in resolution.pegs_removed
        assert abs(torque(board, config)) <= config.tolerance


def test_tipped_out_when_low_side_has_no_pegs() -> None:
    board = board_with((0, 1, BLUE, LARGE), blue_pegs=0, orange_pegs=0)
    resolution = resolve_tilt(board, DEFAULT)
    assert resolution.pegs_removed == ()
    assert resolution.tipped_out is BLUE

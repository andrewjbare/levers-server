"""Undo and replay: the Timeline of positions."""

import pytest

from leverage.errors import IllegalMoveError
from leverage.game import Game
from leverage.geometry import Square
from leverage.timeline import Timeline
from tests.helpers import path


def test_play_undo_and_replay() -> None:
    timeline = Timeline(Game())
    timeline.play(path((4, 3), (4, 4)))  # e3 e4
    timeline.play(path((4, 10), (4, 9)))  # e10 e9
    assert timeline.plies == 2
    assert timeline.history_lengths() == [0, 1, 2]

    after_one = timeline.position(1)
    assert [notation for _, notation in after_one.history] == ["e3 e4"]
    assert after_one.board.piece_at(Square(4, 4)) is not None

    timeline.undo()
    assert timeline.plies == 1
    assert timeline.current.history == after_one.history


def test_past_positions_are_copies() -> None:
    timeline = Timeline(Game())
    timeline.play(path((4, 3), (4, 4)))
    start = timeline.position(0)
    start.apply_move(path((4, 3), (5, 4)))  # changing the copy...
    assert timeline.position(0).history == []  # ...leaves the timeline alone


def test_illegal_move_stores_nothing() -> None:
    timeline = Timeline(Game())
    with pytest.raises(IllegalMoveError):
        timeline.play(path((4, 3), (4, 5)))  # nothing to jump
    assert timeline.plies == 0


def test_bounds() -> None:
    timeline = Timeline(Game())
    with pytest.raises(IndexError):
        timeline.undo()
    with pytest.raises(IndexError):
        timeline.position(1)

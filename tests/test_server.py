"""The web server's game holder: human and computer controllers."""

import pytest

from web.server import BadRequestError, GameState


def first_legal_path(state: GameState) -> list[list[int]]:
    """The path of the first legal move in the current snapshot."""
    path: list[list[int]] = state.snapshot()["legal_moves"][0]["path"]
    return path


def test_new_game_defaults_to_two_humans() -> None:
    snapshot = GameState().reset(None)
    assert snapshot["controllers"] == {"blue": "human", "orange": "human"}
    assert {entry["key"] for entry in snapshot["opponents"]} >= {"max_torque", "random"}


def test_human_against_computer() -> None:
    state = GameState()
    state.reset({"orange": "max_torque"})
    with pytest.raises(BadRequestError, match="human"):
        state.computer_move(None)  # Blue (human) to move

    state.move({"path": first_legal_path(state)})
    with pytest.raises(BadRequestError, match="computer's turn"):
        state.move({"path": first_legal_path(state)})

    snapshot = state.computer_move(None)
    assert snapshot["current_player"] == "blue"


def test_unknown_controller_rejected() -> None:
    with pytest.raises(BadRequestError, match="orange must be one of"):
        GameState().reset({"orange": "nobody"})


def test_continuations_endpoint() -> None:
    state = GameState()
    partial = state.continuations({"path": [[3, 2], [1, 2]]})  # d2 b2
    assert [3, 4] in partial["next"]  # on to d4
    assert partial["complete"] is True
    with pytest.raises(BadRequestError):
        state.continuations({"path": [[4, 3], [4, 5]]})  # e3 e5: nothing to jump
    with pytest.raises(BadRequestError):
        state.continuations({"path": []})


def test_undo_against_a_computer_takes_back_its_reply_too() -> None:
    state = GameState()
    state.reset({"orange": "random"})
    state.move({"path": first_legal_path(state)})
    state.computer_move(None)
    assert state.snapshot()["plies"] == 2
    snapshot = state.undo(None)
    assert snapshot["plies"] == 0  # back to Blue (the human) to move
    assert snapshot["current_player"] == "blue"
    with pytest.raises(BadRequestError, match="no move to undo"):
        state.undo(None)


def test_undo_between_humans_takes_back_one_move() -> None:
    state = GameState()
    state.move({"path": first_legal_path(state)})
    state.move({"path": first_legal_path(state)})
    assert state.undo(None)["current_player"] == "orange"


def test_position_is_a_read_only_view_of_the_past() -> None:
    state = GameState()
    state.move({"path": first_legal_path(state)})
    past = state.position({"ply": 0})
    assert past["history"] == []
    assert past["legal_moves"] == []
    assert past["plies"] == 1
    assert state.snapshot()["plies"] == 1  # viewing changed nothing
    with pytest.raises(BadRequestError):
        state.position({"ply": 5})


def test_turn_limit_setting_applies_now_and_to_new_games() -> None:
    state = GameState()
    assert state.snapshot()["turn_limit"] == 400
    assert state.settings({"turn_limit": 30})["turn_limit"] == 30
    assert state.reset(None)["turn_limit"] == 30
    assert state.settings({"turn_limit": None})["turn_limit"] is None
    with pytest.raises(BadRequestError, match="turn_limit"):
        state.settings({"turn_limit": 0})

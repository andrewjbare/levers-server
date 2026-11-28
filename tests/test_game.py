"""Turn flow, game end, passing and the JSON snapshot."""

import json

import pytest

from leverage import Game, GameConfig, IllegalMoveError, Move, Player, Square
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, game_with, path

SNAPSHOT_KEYS = {
    "rows",
    "cols",
    "fulcrum_col",
    "peg_cols",
    "safety_zones",
    "weights",
    "tolerance",
    "turn_limit",
    "min_tolerance",
    "pieces",
    "pegs",
    "captured",
    "pegs_lost",
    "history",
    "last_move",
    "torque",
    "tilt",
    "current_player",
    "turn_number",
    "game_over",
    "winner",
    "end_reason",
    "last_events",
    "legal_moves",
}

LOOSE = 100.0
"""A tolerance large enough that balance never interferes with a test."""


def test_new_game_snapshot_matches_schema() -> None:
    snapshot = Game().to_dict()
    assert set(snapshot) == SNAPSHOT_KEYS
    json.dumps(snapshot)
    assert snapshot["rows"] == 9
    assert snapshot["cols"] == 14
    assert snapshot["fulcrum_col"] == 6.5
    assert snapshot["peg_cols"] == {"blue": 0, "orange": 13}
    assert len(snapshot["safety_zones"]["blue"]) == 15
    assert [1, 10] in snapshot["safety_zones"]["orange"]
    assert snapshot["weights"] == {"small": 1.0, "medium": 1.5, "large": 2.0, "peg": 1.0}
    assert snapshot["tolerance"] == 7.0
    assert snapshot["pieces"][0] == {
        "id": 0,
        "player": "blue",
        "size": "large",
        "row": 3,
        "col": 1,
    }
    assert len(snapshot["pieces"]) == 30
    assert snapshot["pegs"] == {"blue": 9, "orange": 9}
    assert snapshot["torque"] == 0.0
    assert snapshot["tilt"] == "level"
    assert snapshot["current_player"] == "blue"
    assert snapshot["turn_number"] == 1
    assert snapshot["game_over"] is False
    assert snapshot["winner"] is None
    assert snapshot["end_reason"] is None
    assert snapshot["last_events"] == []
    assert snapshot["legal_moves"]
    assert all(set(m) == {"path", "captures"} for m in snapshot["legal_moves"])


def test_custom_tolerance_appears_in_snapshot() -> None:
    assert Game(GameConfig(tolerance=5.0)).to_dict()["tolerance"] == 5.0


def test_apply_step_passes_turn_and_logs_event() -> None:
    game = Game()
    result = game.apply_move(Move(path=(Square(4, 3), Square(4, 4))))
    assert result.player is BLUE
    assert result.events == ("Blue moved small e3 → e4",)
    assert not result.game_over
    assert game.current_player is ORANGE
    assert game.turn_number == 2
    snapshot = game.to_dict()
    assert snapshot["last_events"] == ["Blue moved small e3 → e4"]
    assert snapshot["torque"] == 1.0
    json.dumps(snapshot)


def test_illegal_move_raises_and_leaves_game_unchanged() -> None:
    game = Game()
    before = game.to_dict()
    with pytest.raises(IllegalMoveError):
        game.apply_move(path((4, 11), (4, 10)))  # Orange's piece on Blue's turn
    with pytest.raises(IllegalMoveError):
        game.apply_move(path((4, 3), (4, 5)))  # nothing to jump
    assert game.to_dict() == before


def test_apply_move_accepts_any_valid_path_not_just_listed_ones() -> None:
    game = game_with((4, 6, BLUE, SMALL), (4, 7, BLUE, SMALL), (3, 6, BLUE, SMALL), tolerance=LOOSE)
    long_way = path((4, 6), (4, 8), (4, 6), (2, 6))
    assert long_way not in game.legal_moves()
    game.apply_move(long_way)
    assert game.board.piece_at(Square(2, 6)) is not None


def test_capture_reported_in_result_and_events() -> None:
    game = game_with(
        (4, 6, BLUE, MEDIUM), (4, 7, ORANGE, MEDIUM), (8, 8, ORANGE, SMALL), tolerance=LOOSE
    )
    outcome = next(m for m in game.legal_move_outcomes() if m.captures)
    assert outcome.captures == (Square(4, 7),)
    result = game.apply_move(path((4, 6), (4, 8)))
    assert [c.square for c in result.captures] == [Square(4, 7)]
    assert "Blue captured orange medium at e7" in result.events
    assert game.board.is_empty(Square(4, 7))
    assert game.to_dict()["captured"] == {"blue": [], "orange": ["medium"]}
    assert game.to_dict()["last_move"] == {"path": [[4, 6], [4, 8]], "captures": [[4, 7]]}


def test_move_that_tilts_board_costs_a_peg() -> None:
    # Blue large at arm -3.5 (-7) plus Orange small at +0.5 is -6.5 (level);
    # one step outward makes -8.5, and one Blue peg (+6.5) levels it at -2.
    game = game_with((4, 3, BLUE, LARGE), (8, 7, ORANGE, SMALL))
    result = game.apply_move(path((4, 3), (4, 2)))
    assert result.pegs_removed == (BLUE,)
    assert game.board.pegs(BLUE) == 8
    assert game.to_dict()["tilt"] == "level"
    assert game.to_dict()["pegs_lost"] == {"blue": 1, "orange": 0}
    # The move pushed the board to -8.5; one Blue peg (+6.5) settled it at -2.
    assert game.history[-1].torque_before_pegs == -8.5
    assert game.torque() == -2
    assert "Blue's side is down: Blue removes a peg (8 left)" in result.events


def test_tipped_out_player_loses() -> None:
    game = game_with((4, 3, BLUE, LARGE), (8, 7, ORANGE, SMALL), blue_pegs=0, orange_pegs=0)
    result = game.apply_move(path((4, 3), (4, 2)))  # torque -6.5 → -8.5
    assert result.game_over
    assert result.winner is ORANGE
    assert game.is_over
    assert game.winner is ORANGE
    assert game.end_reason is not None
    assert "Blue tipped out" in game.end_reason
    snapshot = game.to_dict()
    assert snapshot["winner"] == "orange"
    assert snapshot["game_over"] is True
    assert snapshot["legal_moves"] == []


def test_mover_can_tip_out_the_opponent() -> None:
    # It does not matter who moved: Orange's side goes down and Orange has no pegs.
    game = game_with(
        (4, 4, BLUE, LARGE),
        (4, 9, ORANGE, LARGE),
        (3, 9, ORANGE, SMALL),
        blue_pegs=0,
        orange_pegs=0,
        tolerance=3.5,
    )
    result = game.apply_move(path((4, 4), (4, 5)))  # torque +2.5 → +4.5
    assert result.winner is BLUE
    assert game.end_reason is not None
    assert "Orange tipped out" in game.end_reason


def test_no_moves_after_game_over() -> None:
    game = game_with((4, 3, BLUE, LARGE), (8, 7, ORANGE, SMALL), blue_pegs=0, orange_pegs=0)
    game.apply_move(path((4, 3), (4, 2)))
    with pytest.raises(IllegalMoveError, match="over"):
        game.apply_move(path((8, 7), (8, 8)))
    assert game.legal_moves() == []


@pytest.mark.parametrize(
    ("blue_pegs", "orange_pegs", "winner", "draw"),
    [(9, 5, BLUE, False), (6, 6, None, True), (5, 9, ORANGE, False)],
)
def test_invasion_ends_game_on_peg_count(
    blue_pegs: int, orange_pegs: int, winner: Player | None, draw: bool
) -> None:
    game = game_with(
        (4, 12, BLUE, SMALL),
        (3, 10, BLUE, MEDIUM),
        (8, 8, ORANGE, SMALL),
        blue_pegs=blue_pegs,
        orange_pegs=orange_pegs,
        tolerance=LOOSE,
    )
    result = game.apply_move(path((3, 10), (3, 11)))
    assert result.game_over
    assert result.winner is winner
    assert result.is_draw is draw
    assert game.end_reason is not None
    assert "invaded" in game.end_reason
    assert game.to_dict()["winner"] == ("draw" if draw else winner and winner.value)


def test_no_invasion_while_a_piece_remains_outside_the_zone() -> None:
    game = game_with(
        (4, 12, BLUE, SMALL), (3, 9, BLUE, MEDIUM), (8, 8, ORANGE, SMALL), tolerance=LOOSE
    )
    result = game.apply_move(path((4, 12), (4, 11)))
    assert not result.game_over


def test_player_without_legal_moves_passes() -> None:
    # Orange's only piece sits in the corner, boxed in by Blue pieces that
    # also cover every square it could jump to.
    blockers = [(0, 11), (1, 11), (1, 12), (0, 10), (2, 10), (2, 12)]
    game = game_with(
        (0, 12, ORANGE, SMALL),
        *[(row, col, BLUE, SMALL) for row, col in blockers],
        (6, 6, BLUE, SMALL),
        tolerance=LOOSE,
    )
    result = game.apply_move(path((6, 6), (6, 7)))
    assert result.passed is ORANGE
    assert "Orange has no legal move and passes" in result.events
    assert not result.game_over
    assert game.current_player is BLUE
    assert game.turn_number == 3


def test_copy_is_independent() -> None:
    game = Game()
    clone = game.copy()
    clone.apply_move(path((4, 3), (4, 4)))
    assert game.current_player is BLUE
    assert game.board.piece_at(Square(4, 3)) is not None


def test_random_playout_snapshots_stay_serialisable() -> None:
    game = Game()
    for _ in range(60):
        if game.is_over:
            break
        moves = game.legal_moves()
        game.apply_move(moves[len(moves) // 2])
        json.dumps(game.to_dict())


@pytest.mark.parametrize(
    ("blue_pegs", "orange_pegs", "winner"),
    [(9, 5, "blue"), (6, 6, "draw"), (5, 9, "orange")],
)
def test_turn_limit_decides_on_pegs(blue_pegs: int, orange_pegs: int, winner: str) -> None:
    game = game_with(
        (4, 6, BLUE, SMALL),
        (4, 8, ORANGE, SMALL),
        blue_pegs=blue_pegs,
        orange_pegs=orange_pegs,
        tolerance=LOOSE,
    )
    game.config = GameConfig(tolerance=LOOSE, turn_limit=2)
    game.apply_move(path((4, 6), (3, 6)))  # turn 1 -> 2: still within the limit
    over_after_first = game.is_over
    game.apply_move(path((4, 8), (3, 8)))  # turn 2 -> 3: past it
    assert not over_after_first
    assert game.is_over
    assert game.to_dict()["winner"] == winner
    assert game.end_reason is not None
    assert "Turn limit of 2 reached" in game.end_reason

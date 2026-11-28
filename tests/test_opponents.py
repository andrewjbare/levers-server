"""Computer opponents, the registry and the match runner."""

import random

import pytest

from leverage.game import Game
from leverage.geometry import SAFETY_ZONES, Square
from leverage.match import play_match
from leverage.opponents import OPPONENTS, create_opponent, describe_opponents
from leverage.opponents.advancer import AdvancerOpponent
from leverage.opponents.deep_search import DeepSearchOpponent, SearchPosition
from leverage.opponents.invader import InvaderOpponent
from leverage.opponents.lookahead import LookaheadOpponent
from leverage.opponents.max_torque import MaxTorqueOpponent
from leverage.opponents.random_mover import RandomOpponent
from leverage.opponents.scoring import score_for, torque_change
from leverage.pieces import Player
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, game_with


@pytest.mark.parametrize("key", list(OPPONENTS))
def test_every_opponent_plays_legal_moves_for_both_colours(key: str) -> None:
    game = Game()
    players = {BLUE: create_opponent(key, seed=1), ORANGE: create_opponent(key, seed=2)}
    for opponent in players.values():
        if isinstance(opponent, DeepSearchOpponent):
            opponent.time_limit = 0.1  # keep the suite fast
    for _ in range(12):
        if game.is_over:
            break
        move = players[game.current_player].choose_move(game)
        assert move in game.legal_moves()
        game.apply_move(move)


@pytest.mark.parametrize("key", list(OPPONENTS))
def test_same_seed_same_choice(key: str) -> None:
    game = Game()
    assert create_opponent(key, seed=7).choose_move(game) == create_opponent(
        key, seed=7
    ).choose_move(game)


def test_max_torque_prefers_capture_that_tips_hardest() -> None:
    # Stepping the small forward adds +1; jumping the orange medium adds +2
    # for the small and removes the medium's -1.5, so +3.5 in all.
    game = game_with((4, 5, BLUE, SMALL), (4, 6, ORANGE, MEDIUM), (0, 12, ORANGE, SMALL))
    move = MaxTorqueOpponent(seed=0).choose_move(game)
    assert move.destination == Square(4, 7)


@pytest.mark.parametrize(
    ("player", "start_col", "best_col"),
    [(BLUE, 6, 7), (ORANGE, 8, 7)],
)
def test_max_torque_pushes_toward_the_opponent(
    player: Player, start_col: int, best_col: int
) -> None:
    game = game_with((4, start_col, player, LARGE), (0, 1, player.opponent, SMALL), to_move=player)
    move = MaxTorqueOpponent(seed=0).choose_move(game)
    assert move.destination.col == best_col


def test_advancer_takes_the_longest_forward_move() -> None:
    game = game_with((4, 3, BLUE, LARGE), (4, 5, BLUE, SMALL), (4, 6, BLUE, SMALL))
    move = AdvancerOpponent(seed=0).choose_move(game)
    assert (move.origin, move.destination) == (Square(4, 5), Square(4, 7))


def test_advancer_breaks_ties_with_the_heaviest_piece() -> None:
    game = game_with((4, 3, BLUE, LARGE), (1, 5, BLUE, SMALL), (0, 12, ORANGE, SMALL))
    move = AdvancerOpponent(seed=0).choose_move(game)
    assert move.origin == Square(4, 3)


def test_registry_keys_match_classes() -> None:
    assert [entry["key"] for entry in describe_opponents()] == list(OPPONENTS)
    assert isinstance(create_opponent("random"), RandomOpponent)
    with pytest.raises(KeyError, match="unknown opponent"):
        create_opponent("nobody")


def test_match_ends_with_a_result() -> None:
    result = play_match(create_opponent("max_torque", 1), create_opponent("random", 2))
    assert result.turns >= 1
    assert result.reason


def test_match_turn_limit_decides_on_pegs() -> None:
    result = play_match(create_opponent("random", 1), create_opponent("random", 2), turn_limit=3)
    assert result.reason == "turn limit of 3 reached"
    assert result.turns == 4


def test_lookahead_takes_an_immediate_win() -> None:
    # Torque is +5.5 with neither side holding pegs; moving the large to
    # column 10 makes it +7.5, tipping Orange out.
    game = game_with((4, 9, BLUE, LARGE), (0, 7, ORANGE, SMALL), blue_pegs=0, orange_pegs=0)
    move = LookaheadOpponent(seed=0).choose_move(game)
    game.apply_move(move)
    assert game.winner is BLUE


def test_lookahead_avoids_a_move_that_gets_captured() -> None:
    # Any step to column 9 puts Blue's medium next to Orange's small, which
    # can jump and capture it. Max Torque walks in; Lookahead stays away.
    pieces = ((4, 8, BLUE, MEDIUM), (4, 10, ORANGE, SMALL))
    greedy = MaxTorqueOpponent(seed=0).choose_move(game_with(*pieces, tolerance=100.0))
    careful = LookaheadOpponent(seed=0).choose_move(game_with(*pieces, tolerance=100.0))
    assert greedy.destination.col == 9
    assert careful.destination.col < 9


def quick_deep_search() -> DeepSearchOpponent:
    """Deep Search with a short time limit so tests stay fast."""
    opponent = DeepSearchOpponent(seed=0)
    opponent.time_limit = 0.3
    return opponent


def test_deep_search_takes_an_immediate_win() -> None:
    game = game_with((4, 9, BLUE, LARGE), (0, 7, ORANGE, SMALL), blue_pegs=0, orange_pegs=0)
    game.apply_move(quick_deep_search().choose_move(game))
    assert game.winner is BLUE


def test_deep_search_avoids_a_move_that_gets_captured() -> None:
    game = game_with((4, 8, BLUE, MEDIUM), (4, 10, ORANGE, SMALL), tolerance=100.0)
    assert quick_deep_search().choose_move(game).destination.col < 9


def test_deep_search_looks_deeper_than_lookahead() -> None:
    opponent = quick_deep_search()
    opponent.choose_move(Game())
    assert opponent.depth_reached >= 2


def test_torque_change_matches_a_full_recount() -> None:
    game = game_with(
        (4, 6, BLUE, SMALL), (4, 7, ORANGE, MEDIUM), (3, 5, BLUE, LARGE), tolerance=100.0
    )
    for legal in game.legal_move_outcomes():
        after = game.copy()
        after.apply_move(legal.move)
        assert game.torque() + torque_change(game.board, legal, game.config) == after.torque()


def test_invader_progress_bookkeeping_matches_a_recount() -> None:
    invader = InvaderOpponent(seed=0)
    rng = random.Random(4)
    game = Game()
    progress = invader._root_features(game)
    for _ in range(80):
        if game.is_over:
            break
        legal = rng.choice(game.legal_move_outcomes())
        node = SearchPosition(game.board, game.torque(), game.current_player, progress)
        progress = invader._features_after(node, legal)
        game.apply_move(legal.move)
        assert progress == invader._root_features(game)


def test_invader_steps_into_the_zone_when_ahead() -> None:
    # Blue leads on pegs. Stepping the small from i9 to h10 (inside Orange's
    # zone) or to i10 shifts the same weight; only Invader cares which.
    for seed in range(5):
        game = game_with((8, 9, BLUE, SMALL), (0, 1, ORANGE, SMALL), orange_pegs=5, tolerance=100.0)
        invader = InvaderOpponent(seed=seed)
        invader.time_limit = 0.3
        move = invader.choose_move(game)
        assert move.destination in SAFETY_ZONES[ORANGE]


def test_invader_scores_like_deep_search_when_pegs_are_level() -> None:
    invader = InvaderOpponent(seed=0)
    pegs = {BLUE: 7, ORANGE: 7}
    progress = {BLUE: 40.0, ORANGE: 12.0}
    assert invader._evaluate(BLUE, pegs, 3.0, progress) == score_for(BLUE, pegs, 3.0)
    ahead = {BLUE: 8, ORANGE: 7}
    assert invader._evaluate(BLUE, ahead, 3.0, progress) == score_for(BLUE, ahead, 3.0) + 40.0

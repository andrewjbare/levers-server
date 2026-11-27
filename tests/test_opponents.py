"""Computer opponents, the registry and the match runner."""

import pytest

from leverage.game import Game
from leverage.geometry import Square
from leverage.match import play_match
from leverage.opponents import OPPONENTS, create_opponent, describe_opponents
from leverage.opponents.advancer import AdvancerOpponent
from leverage.opponents.max_torque import MaxTorqueOpponent
from leverage.opponents.random_mover import RandomOpponent
from leverage.pieces import Player
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, game_with


@pytest.mark.parametrize("key", list(OPPONENTS))
def test_every_opponent_plays_legal_moves_for_both_colours(key: str) -> None:
    game = Game()
    players = {BLUE: create_opponent(key, seed=1), ORANGE: create_opponent(key, seed=2)}
    for _ in range(30):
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

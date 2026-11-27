"""Movement, jumping, capturing and legal-move generation."""

import pytest

from leverage.board import Board
from leverage.errors import IllegalMoveError
from leverage.game import Game
from leverage.geometry import Square, is_playable, parse_square_name
from leverage.moves import LegalMove, Move, apply_path, legal_moves, validate_move
from tests.helpers import BLUE, LARGE, MEDIUM, ORANGE, SMALL, board_with, path


def outcomes(board: Board, origin: tuple[int, int]) -> dict[Square, LegalMove]:
    """Legal moves of the piece on ``origin``, keyed by destination (no captures)."""
    return {
        legal.move.destination: legal
        for legal in legal_moves(board, BLUE)
        if legal.move.origin == Square(*origin)
    }


# Steps


def test_lone_piece_can_step_in_all_eight_directions() -> None:
    board = board_with((4, 6, BLUE, SMALL))
    moves = outcomes(board, (4, 6))
    assert set(moves) == {Square(4 + dr, 6 + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)} - {
        Square(4, 6)
    }
    assert all(len(m.move.path) == 2 and m.captures == () for m in moves.values())


def test_step_into_peg_column_is_forbidden() -> None:
    board = board_with((4, 1, BLUE, SMALL))
    assert all(sq.col >= 1 for sq in outcomes(board, (4, 1)))
    with pytest.raises(IllegalMoveError, match="peg column"):
        validate_move(board, BLUE, path((4, 1), (4, 0)))


def test_step_onto_occupied_square_is_illegal() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, ORANGE, SMALL))
    with pytest.raises(IllegalMoveError, match="occupied"):
        validate_move(board, BLUE, path((4, 6), (4, 7)))


def test_step_applies_to_board() -> None:
    board = board_with((4, 6, BLUE, SMALL))
    assert apply_path(board, BLUE, path((4, 6), (5, 7))) == ()
    assert board.is_empty(Square(4, 6))
    assert board.piece_at(Square(5, 7)) is not None


# Jumps


def test_single_jump_over_enemy_small_piece() -> None:
    board = board_with((4, 6, BLUE, MEDIUM), (4, 7, ORANGE, SMALL))
    assert validate_move(board, BLUE, path((4, 6), (4, 8))) == ()
    assert Square(4, 8) in outcomes(board, (4, 6))


def test_jumping_own_pieces_is_allowed_and_never_captures() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, BLUE, MEDIUM), (3, 8, BLUE, LARGE))
    move = path((4, 6), (4, 8), (2, 8))
    assert validate_move(board, BLUE, move) == ()


def test_chained_jumps_may_change_direction() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, ORANGE, SMALL), (5, 8, ORANGE, SMALL))
    move = path((4, 6), (4, 8), (6, 8))
    assert validate_move(board, BLUE, move) == ()
    assert outcomes(board, (4, 6))[Square(6, 8)].move == move


def test_jump_landing_must_be_empty_and_middle_occupied() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, ORANGE, SMALL), (4, 8, ORANGE, SMALL))
    with pytest.raises(IllegalMoveError, match="occupied"):
        validate_move(board, BLUE, path((4, 6), (4, 8)))
    with pytest.raises(IllegalMoveError, match="no piece"):
        validate_move(board, BLUE, path((4, 6), (2, 6)))


def test_jump_into_peg_column_is_forbidden() -> None:
    board = board_with((4, 2, BLUE, SMALL), (4, 1, BLUE, SMALL))
    assert Square(4, 0) not in outcomes(board, (4, 2))
    with pytest.raises(IllegalMoveError, match="peg column"):
        validate_move(board, BLUE, path((4, 2), (4, 0)))


def test_steps_and_jumps_cannot_be_mixed() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, ORANGE, SMALL))
    with pytest.raises(IllegalMoveError, match="step"):
        validate_move(board, BLUE, path((4, 6), (4, 8), (4, 9)))
    with pytest.raises(IllegalMoveError, match="step"):
        validate_move(board, BLUE, path((4, 6), (3, 6), (3, 8)))


def test_jumping_back_and_forth_is_unlimited() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, BLUE, SMALL), (3, 6, BLUE, SMALL))
    # Back and forth over the same piece as often as the player likes.
    there_and_back = [(4, 6), (4, 8)] * 5 + [(4, 6), (2, 6)]
    assert validate_move(board, BLUE, path(*there_and_back)) == ()
    assert validate_move(board, BLUE, path((4, 6), (4, 8), (4, 6), (4, 8))) == ()


def test_chain_may_end_on_its_origin() -> None:
    # Out and back is a legal (if pointless) move, and the generator finds it.
    board = board_with((4, 6, BLUE, SMALL), (4, 7, BLUE, SMALL))
    assert validate_move(board, BLUE, path((4, 6), (4, 8), (4, 6))) == ()
    assert Square(4, 6) in outcomes(board, (4, 6))


def test_returning_home_after_a_capture_keeps_the_capture() -> None:
    # A small captures an orange medium, then loops back to its starting
    # square over its own pieces; the move still captures.
    board = board_with(
        (4, 6, BLUE, SMALL),
        (4, 7, ORANGE, MEDIUM),
        (3, 8, BLUE, SMALL),
        (2, 7, BLUE, SMALL),
        (3, 6, BLUE, SMALL),
    )
    loop = path((4, 6), (4, 8), (2, 8), (2, 6), (4, 6))
    assert validate_move(board, BLUE, loop) == (Square(4, 7),)


def test_legal_moves_keep_a_shortest_path_per_outcome() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, BLUE, SMALL), (3, 6, BLUE, SMALL))
    assert outcomes(board, (4, 6))[Square(2, 6)].move == path((4, 6), (2, 6))


# Capturing


def test_medium_captures_enemy_medium_outside_safety_zones() -> None:
    board = board_with((4, 6, BLUE, MEDIUM), (4, 7, ORANGE, MEDIUM))
    assert validate_move(board, BLUE, path((4, 6), (4, 8))) == (Square(4, 7),)
    assert outcomes(board, (4, 6))[Square(4, 8)].captures == (Square(4, 7),)
    captures = apply_path(board, BLUE, path((4, 6), (4, 8)))
    assert [c.piece.size for c in captures] == [MEDIUM]
    assert board.is_empty(Square(4, 7))


def test_small_captures_enemy_large() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 7, ORANGE, LARGE))
    assert validate_move(board, BLUE, path((4, 6), (4, 8))) == (Square(4, 7),)


def test_small_pieces_are_never_captured() -> None:
    board = board_with((4, 6, BLUE, MEDIUM), (4, 7, ORANGE, SMALL))
    assert validate_move(board, BLUE, path((4, 6), (4, 8))) == ()


def test_large_pieces_never_capture() -> None:
    board = board_with((4, 6, BLUE, LARGE), (4, 7, ORANGE, MEDIUM))
    assert validate_move(board, BLUE, path((4, 6), (4, 8))) == ()


@pytest.mark.parametrize(
    ("origin", "jumped", "landing"),
    [
        ((4, 4), (4, 3), (4, 2)),  # inside Blue's own safety zone
        ((4, 10), (4, 11), (4, 12)),  # inside Orange's safety zone
    ],
)
def test_no_capture_inside_either_safety_zone(
    origin: tuple[int, int], jumped: tuple[int, int], landing: tuple[int, int]
) -> None:
    board = board_with((*origin, BLUE, MEDIUM), (*jumped, ORANGE, MEDIUM))
    assert validate_move(board, BLUE, path(origin, landing)) == ()


def test_captured_piece_is_removed_mid_chain() -> None:
    board = board_with(
        (4, 6, BLUE, MEDIUM), (4, 7, ORANGE, MEDIUM), (5, 8, ORANGE, LARGE), (3, 8, BLUE, SMALL)
    )
    # Capture e7 then f8 in one chain.
    move = path((4, 6), (4, 8), (6, 8))
    assert validate_move(board, BLUE, move) == (Square(4, 7), Square(5, 8))
    # The captured piece has vanished, so it cannot be jumped a second time.
    with pytest.raises(IllegalMoveError, match="no piece on e7"):
        validate_move(board, BLUE, path((4, 6), (4, 8), (4, 6), (2, 6)))
    # Without the capture the chain would have continued over a still-present piece.
    assert Square(4, 6) not in outcomes(board, (4, 6))


def test_capture_on_one_hop_does_not_change_the_board_when_validating() -> None:
    board = board_with((4, 6, BLUE, MEDIUM), (4, 7, ORANGE, MEDIUM))
    validate_move(board, BLUE, path((4, 6), (4, 8)))
    assert board.piece_at(Square(4, 7)) is not None


# Ownership and malformed moves


def test_cannot_move_opponent_piece_or_empty_square() -> None:
    board = board_with((4, 6, BLUE, SMALL), (4, 9, ORANGE, SMALL))
    with pytest.raises(IllegalMoveError, match="belongs to Orange"):
        validate_move(board, BLUE, path((4, 9), (4, 10)))
    with pytest.raises(IllegalMoveError, match="no piece"):
        validate_move(board, BLUE, path((5, 5), (5, 6)))


def test_too_far_or_too_short_paths_are_illegal() -> None:
    board = board_with((4, 6, BLUE, SMALL))
    with pytest.raises(IllegalMoveError, match="neither a step nor a jump"):
        validate_move(board, BLUE, path((4, 6), (4, 9)))
    with pytest.raises(IllegalMoveError, match="origin"):
        validate_move(board, BLUE, path((4, 6)))
    with pytest.raises(IllegalMoveError, match="off the board"):
        validate_move(board, BLUE, path((4, 6), (9, 6)))


def test_move_dict_round_trip() -> None:
    move = path((4, 3), (4, 5), (2, 5))
    data = move.to_dict()
    assert data == {"path": [[4, 3], [4, 5], [2, 5]]}
    assert Move.from_dict(data) == move
    assert Move.from_dict(data).path[0] == Square(4, 3)


@pytest.mark.parametrize(
    "data",
    [{}, {"path": "4,3"}, {"path": [[4, 3, 1]]}, {"path": [["4", 3]]}, {"path": [[True, 3]]}],
)
def test_move_from_malformed_dict(data: dict[str, object]) -> None:
    with pytest.raises(IllegalMoveError):
        Move.from_dict(data)


def test_every_generated_move_validates_in_the_initial_position() -> None:
    board = Board.initial()
    for player in (BLUE, ORANGE):
        generated = legal_moves(board, player)
        assert generated
        keys = {(m.move.origin, m.move.destination, frozenset(m.captures)) for m in generated}
        assert len(keys) == len(generated)
        for legal in generated:
            assert validate_move(board, player, legal.move) == legal.captures
            assert all(is_playable(sq) for sq in legal.move.path)


def test_continuations_reach_chains_the_move_list_drops() -> None:
    # Regression: in the crowded opening, d2 can jump its own pieces c2 then
    # c3 (d2 b2 d4). legal_moves() keeps only one path to d4, so a UI that
    # followed it could not continue from b2. continuations() must.
    game = Game()
    d2, b2, d4 = (parse_square_name(name) for name in ("d2", "b2", "d4"))
    assert b2 in game.continuations((d2,)).next_squares
    partial = game.continuations((d2, b2))
    assert d4 in partial.next_squares
    assert partial.complete


def test_continuations_may_pass_back_over_the_start() -> None:
    # e1 jumps d1 to c1, then back over d1 to e1, then on over f1 to g1.
    game = Game()
    e1, c1, g1 = (parse_square_name(name) for name in ("e1", "c1", "g1"))
    partial = game.continuations((e1, c1))
    assert e1 in partial.next_squares
    back_home = game.continuations((e1, c1, e1))
    assert back_home.complete  # stopping back on the start is allowed
    assert g1 in back_home.next_squares
    game.apply_move(Move((e1, c1, e1, g1)))


def test_continuations_after_a_step_are_finished() -> None:
    game = Game()
    e3, e4 = parse_square_name("e3"), parse_square_name("e4")
    partial = game.continuations((e3, e4))
    assert partial.complete
    assert partial.next_squares == ()


def test_continuations_reject_an_illegal_path() -> None:
    game = Game()
    with pytest.raises(IllegalMoveError):
        game.continuations((parse_square_name("e3"), parse_square_name("e5")))  # nothing to jump

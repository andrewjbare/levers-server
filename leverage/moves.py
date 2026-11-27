"""Moves: their representation, validation, and legal-move generation.

Rules implemented here:

* A move relocates one of the mover's own pieces and is written as a path of
  squares ``[origin, hop1, hop2, ...]``.
* **Step:** one square in any of the 8 directions onto an empty playable
  square. A step is the whole move (a path of length 2).
* **Jump:** over an adjacent occupied square (either colour) onto the empty
  playable square directly beyond, in any of the 8 directions. Jumps may be
  chained and may change direction; steps and jumps cannot be mixed.
* Within one chain the same directed hop ``(from, to)`` may not be repeated
  (reversing a hop is allowed), and a move may not end on its origin.
* Pieces never enter the peg columns.
* **Capture:** a hop over an enemy piece removes it immediately (mid-chain) iff
  the mover is small or medium, the jumped piece is medium or large, and the
  jumped piece is not standing in either safety zone. Capture is mandatory.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Final

from leverage.board import Board
from leverage.errors import IllegalMoveError
from leverage.geometry import DIRECTIONS, Square, in_any_safety_zone, is_playable, on_board
from leverage.pieces import Piece, Player, can_capture, is_capturable

JUMP_LENGTH: Final = 2
"""A jump lands two squares away: over the adjacent piece, onto the next square."""

MIN_PATH_LENGTH: Final = 2
"""Every move names at least its origin and one destination."""


@dataclass(frozen=True, slots=True)
class Move:
    """A move given as the path of squares the piece visits, origin first."""

    path: tuple[Square, ...]

    def __post_init__(self) -> None:
        # Accept plain (row, col) tuples for convenience; store real Squares.
        object.__setattr__(self, "path", tuple(Square(*sq) for sq in self.path))

    @property
    def origin(self) -> Square:
        """Where the moving piece starts."""
        return self.path[0]

    @property
    def destination(self) -> Square:
        """Where the moving piece ends."""
        return self.path[-1]

    def to_dict(self) -> dict[str, list[list[int]]]:
        """JSON form: ``{"path": [[row, col], ...]}``."""
        return {"path": [[sq.row, sq.col] for sq in self.path]}

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> Move:
        """Parse the JSON form produced by :meth:`to_dict`.

        Raises :class:`IllegalMoveError` if the data is malformed.
        """
        raw_path = data.get("path")
        if not isinstance(raw_path, list | tuple):
            raise IllegalMoveError('a move needs a "path" list of [row, col] pairs')
        return cls(tuple(_parse_square(item) for item in raw_path))

    def __str__(self) -> str:
        return " → ".join(str(sq) for sq in self.path)


def _parse_square(item: object) -> Square:
    """Turn a JSON ``[row, col]`` pair into a :class:`Square`."""
    if (
        not isinstance(item, list | tuple)
        or len(item) != len(Square._fields)
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in item)
    ):
        raise IllegalMoveError(
            f"each path entry must be a [row, col] pair of integers, got {item!r}"
        )
    row, col = item
    return Square(row, col)


@dataclass(frozen=True, slots=True)
class Capture:
    """A piece removed by a jump, and the square it was standing on."""

    square: Square
    piece: Piece


@dataclass(frozen=True, slots=True)
class LegalMove:
    """A legal move together with the squares whose pieces it captures."""

    move: Move
    captures: tuple[Square, ...]

    def to_dict(self) -> dict[str, list[list[int]]]:
        """JSON form: ``{"path": [[r, c], ...], "captures": [[r, c], ...]}``."""
        return {
            "path": self.move.to_dict()["path"],
            "captures": [[sq.row, sq.col] for sq in self.captures],
        }


# Single-hop geometry


def is_step(origin: Square, target: Square) -> bool:
    """Whether ``target`` is one of the 8 squares adjacent to ``origin``."""
    return origin != target and max(abs(target.row - origin.row), abs(target.col - origin.col)) == 1


def jumped_square(origin: Square, target: Square) -> Square | None:
    """The square jumped over by a hop ``origin -> target``, if it is a jump.

    A jump goes exactly two squares in one of the 8 directions; anything else
    returns ``None``.
    """
    d_row, d_col = target.row - origin.row, target.col - origin.col
    if (d_row, d_col) == (0, 0) or {abs(d_row), abs(d_col)} - {0, JUMP_LENGTH}:
        return None
    return Square(origin.row + d_row // JUMP_LENGTH, origin.col + d_col // JUMP_LENGTH)


def captures_when_jumping(mover: Piece, jumped: Piece, jumped_at: Square) -> bool:
    """Whether jumping ``jumped`` (standing on ``jumped_at``) captures it.

    All must hold: it is an enemy, the mover can capture (not large), the
    jumped piece can be captured (not small), and it is outside both safety
    zones.
    """
    return (
        jumped.player is not mover.player
        and can_capture(mover.size)
        and is_capturable(jumped.size)
        and not in_any_safety_zone(jumped_at)
    )


# Validation and execution


def apply_path(board: Board, player: Player, move: Move) -> tuple[Capture, ...]:
    """Play ``move`` for ``player`` on ``board``, hop by hop, and return captures.

    Mutates ``board``; pass a copy if the move might be illegal, because the
    board is left half-updated when :class:`IllegalMoveError` is raised.
    """
    if len(move.path) >= MIN_PATH_LENGTH and move.destination == move.origin:
        raise IllegalMoveError("a move may not end where it started")
    return _play_path(board, player, move.path)


def _play_path(board: Board, player: Player, path: tuple[Square, ...]) -> tuple[Capture, ...]:
    """Play ``path`` hop by hop on ``board`` and return the captures.

    Shared by complete moves and partial ones; unlike :func:`apply_path` it
    allows the path to end on its origin (a chain may pass back over its
    starting square, it just may not stop there).
    """
    piece = _check_path_shape(board, player, path)
    if len(path) == MIN_PATH_LENGTH and is_step(*path):
        _require_empty(board, path[-1])
        board.move_piece(*path)
        return ()

    captures: list[Capture] = []
    used_hops: set[tuple[Square, Square]] = set()
    for here, there in pairwise(path):
        if is_step(here, there):
            raise IllegalMoveError(
                f"{here} → {there} is a step; a step must be the whole move and "
                "cannot be mixed with jumps"
            )
        over = jumped_square(here, there)
        if over is None:
            raise IllegalMoveError(
                f"{here} → {there} is neither a step nor a jump over an adjacent square"
            )
        if (here, there) in used_hops:
            raise IllegalMoveError(f"the hop {here} → {there} is repeated within one move")
        used_hops.add((here, there))
        jumped = board.piece_at(over)
        if jumped is None:
            raise IllegalMoveError(f"cannot jump {here} → {there}: there is no piece on {over}")
        _require_empty(board, there)
        board.move_piece(here, there)
        if captures_when_jumping(piece, jumped, over):
            board.remove_piece(over)
            captures.append(Capture(over, jumped))
    return tuple(captures)


def validate_move(board: Board, player: Player, move: Move) -> tuple[Square, ...]:
    """Check ``move`` without changing ``board``; return the squares it captures.

    Raises :class:`IllegalMoveError` with an explanation if the move is illegal.
    """
    return tuple(capture.square for capture in apply_path(board.copy(), player, move))


def _check_path_shape(board: Board, player: Player, path: tuple[Square, ...]) -> Piece:
    """Checks that do not depend on the hop type; returns the moving piece."""
    if len(path) < MIN_PATH_LENGTH:
        raise IllegalMoveError("a move needs an origin and at least one destination square")
    for square in path:
        if not on_board(square):
            raise IllegalMoveError(f"{square} is off the board")
        if not is_playable(square):
            raise IllegalMoveError(f"{square} is in a scoring-peg column; pieces cannot go there")
    piece = board.piece_at(path[0])
    if piece is None:
        raise IllegalMoveError(f"there is no piece on {path[0]}")
    if piece.player is not player:
        raise IllegalMoveError(f"the piece on {path[0]} belongs to {piece.player.label}")
    return piece


def _require_empty(board: Board, square: Square) -> None:
    if not board.is_empty(square):
        raise IllegalMoveError(f"{square} is occupied")


# Building a move one hop at a time


@dataclass(frozen=True, slots=True)
class PartialMove:
    """Where a move that has visited ``path`` so far can go next.

    ``next_squares`` are the squares that may be added to the path;
    ``complete`` says whether the path is already a legal move by itself (a
    jump chain may be both complete and continuable); ``captures`` are the
    squares captured so far.
    """

    next_squares: tuple[Square, ...]
    complete: bool
    captures: tuple[Square, ...]

    def to_dict(self) -> dict[str, object]:
        """JSON form: ``{"next": [[r, c], ...], "complete": bool, "captures": [...]}``."""
        return {
            "next": [[sq.row, sq.col] for sq in self.next_squares],
            "complete": self.complete,
            "captures": [[sq.row, sq.col] for sq in self.captures],
        }


def continuations(board: Board, player: Player, path: Sequence[Square]) -> PartialMove:
    """Squares that may extend a move begun along ``path`` (at least the origin).

    Unlike :func:`legal_moves`, which keeps one path per outcome, this follows
    the rules hop by hop, so every legal chain can be built: a piece may jump
    any piece, in or out of a safety zone, and may pass back over its own
    starting square (it just may not stop there). Raises
    :class:`IllegalMoveError` if ``path`` itself is not a legal start.
    """
    squares = tuple(path)
    origin = squares[0]
    piece = board.piece_at(origin)
    if piece is None or piece.player is not player:
        raise IllegalMoveError(f"{player.label} has no piece on {origin}")

    if len(squares) == 1:
        steps = [
            origin.offset(d_row, d_col)
            for d_row, d_col in DIRECTIONS
            if is_playable(origin.offset(d_row, d_col))
            and board.is_empty(origin.offset(d_row, d_col))
        ]
        jumps = _open_hops(board, piece, origin, used=set(), origin=origin)
        return PartialMove(tuple(steps + jumps), complete=False, captures=())

    working = board.copy()
    captures = tuple(c.square for c in _play_path(working, player, squares))
    if is_step(squares[0], squares[1]):
        return PartialMove((), complete=True, captures=())
    used = set(pairwise(squares))
    return PartialMove(
        tuple(_open_hops(working, piece, squares[-1], used, origin)),
        complete=squares[-1] != origin,
        captures=captures,
    )


def _open_hops(
    board: Board,
    piece: Piece,
    here: Square,
    used: set[tuple[Square, Square]],
    origin: Square | None,
) -> list[Square]:
    """Landing squares of the jumps ``piece`` (standing on ``here``) can make.

    A hop may not repeat one already in ``used``. Landing on ``origin`` is
    only offered when the chain could carry on from there, since a move may
    not end on its origin; pass ``origin=None`` to skip that check.
    """
    landings = []
    for d_row, d_col in DIRECTIONS:
        over, there = here.offset(d_row, d_col), here.offset(2 * d_row, 2 * d_col)
        jumped = board.piece_at(over)
        if (
            jumped is None
            or not is_playable(there)
            or not board.is_empty(there)
            or (here, there) in used
        ):
            continue
        if there == origin:
            # Try the hop on a scratch board and see whether any jump follows.
            scratch = board.copy()
            scratch.move_piece(here, there)
            if captures_when_jumping(piece, jumped, over):
                scratch.remove_piece(over)
            if not _open_hops(scratch, piece, there, used | {(here, there)}, origin=None):
                continue
        landings.append(there)
    return landings


# Legal-move generation

type OutcomeKey = tuple[Square, Square, frozenset[Square]]
"""A move's outcome: (origin, destination, captured squares)."""


def legal_moves(board: Board, player: Player) -> list[LegalMove]:
    """Every distinct legal move for ``player``.

    Moves are deduplicated by outcome ``(origin, destination, captures)``;
    for each outcome a shortest path is kept. ``board`` is not changed.
    """
    best: dict[OutcomeKey, LegalMove] = {}

    def record(path: list[Square], captured: Iterable[Square]) -> None:
        captures = tuple(captured)
        key = (path[0], path[-1], frozenset(captures))
        known = best.get(key)
        if known is None or len(path) < len(known.move.path):
            best[key] = LegalMove(Move(tuple(path)), captures)

    for origin, piece in sorted(board.pieces_of(player)):
        for d_row, d_col in DIRECTIONS:
            target = origin.offset(d_row, d_col)
            if is_playable(target) and board.is_empty(target):
                record([origin, target], ())
        _JumpSearch(board.copy(), piece, origin, record).run()
    return list(best.values())


class _JumpSearch:
    """Depth-first search over the jump chains of one piece.

    The search plays hops on its own scratch board (capturing mid-chain, as
    the rules require) and undoes them on the way back. It never repeats a
    directed hop. It also skips a hop that would recreate a state already on
    the current chain (same square, same captures): everything reachable from
    the later visit is reachable, more briefly, from the earlier one.
    """

    def __init__(
        self,
        board: Board,
        piece: Piece,
        origin: Square,
        record: Callable[[list[Square], Iterable[Square]], None],
    ) -> None:
        self.board = board
        self.piece = piece
        self.origin = origin
        self.record = record
        self.path: list[Square] = [origin]
        self.captured: list[Square] = []
        self.used_hops: set[tuple[Square, Square]] = set()
        self.states_on_chain: set[tuple[Square, frozenset[Square]]] = {(origin, frozenset())}

    def run(self) -> None:
        """Explore every chain from the origin, reporting each to ``record``."""
        here = self.path[-1]
        for d_row, d_col in DIRECTIONS:
            over = here.offset(d_row, d_col)
            there = over.offset(d_row, d_col)
            jumped = self.board.piece_at(over)
            if (
                jumped is None
                or not is_playable(there)
                or not self.board.is_empty(there)
                or (here, there) in self.used_hops
            ):
                continue
            self._explore_hop(here, over, there, jumped)

    def _explore_hop(self, here: Square, over: Square, there: Square, jumped: Piece) -> None:
        captures = captures_when_jumping(self.piece, jumped, over)
        new_captured = frozenset(self.captured) | ({over} if captures else set())
        state = (there, new_captured)
        if state in self.states_on_chain:
            return

        self.board.move_piece(here, there)
        if captures:
            self.board.remove_piece(over)
            self.captured.append(over)
        self.used_hops.add((here, there))
        self.path.append(there)
        self.states_on_chain.add(state)

        if there != self.origin:
            self.record(self.path, self.captured)
        self.run()

        self.states_on_chain.discard(state)
        self.path.pop()
        self.used_hops.discard((here, there))
        if captures:
            self.captured.pop()
            self.board.place(over, jumped)
        self.board.move_piece(there, here)

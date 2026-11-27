"""Board geometry: squares, columns, the fulcrum, safety zones and the start.

Rules implemented here:

* The board has 9 rows (0..8, top to bottom) and 14 columns (0..13).
* Column 0 holds BLUE's scoring pegs and column 13 ORANGE's. Pieces may never
  enter a peg column, so only columns 1..12 are playable: the board is 12
  ranks long.
* The fulcrum sits halfway along, between columns 6 and 7 (position 6.5); a
  square's lever arm is ``col - 6.5`` (negative on BLUE's side, positive on
  ORANGE's). No square sits exactly over the fulcrum.
* Each player has a 15-square safety zone on their own side. ORANGE's zone is
  the mirror image of BLUE's (``col -> 13 - col``).
* Each player starts with 3 large, 5 medium and 7 small pieces, filling their
  own safety zone exactly.

Square names work like chess coordinates, with BLUE in the role of White:
seen from BLUE's end, files ``a``..``i`` run left to right (``a`` is row 0)
and ranks ``1``..``12`` run away from BLUE (rank = column). The scoring-peg
columns have no names. So ``a1`` is the near-left corner for BLUE and ``i12``
the near-left corner for ORANGE.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final, NamedTuple

from leverage.pieces import PieceSize, Player


class Square(NamedTuple):
    """A board square addressed by ``(row, col)``."""

    row: int
    col: int

    def offset(self, d_row: int, d_col: int) -> Square:
        """The square ``d_row`` rows and ``d_col`` columns away."""
        return Square(self.row + d_row, self.col + d_col)

    def __str__(self) -> str:
        """Chess-style name such as ``"c11"``; ``(row,col)`` off the playable area."""
        return square_name(self) if is_playable(self) else f"({self.row},{self.col})"


ROWS: Final = 9
COLS: Final = 14
LAST_COL: Final = COLS - 1
FULCRUM_COL: Final = LAST_COL / 2
"""Position of the fulcrum along the board: 6.5, halfway between columns 6 and 7."""

PEG_COLUMN: Final = MappingProxyType({Player.BLUE: 0, Player.ORANGE: LAST_COL})
"""The column holding each player's scoring pegs (never playable)."""

PEGS_PER_PLAYER: Final = ROWS
"""Each player starts with one scoring peg in every row of their peg column."""

DIRECTIONS: Final[tuple[tuple[int, int], ...]] = tuple(
    (d_row, d_col) for d_row in (-1, 0, 1) for d_col in (-1, 0, 1) if (d_row, d_col) != (0, 0)
)
"""The 8 compass directions as ``(d_row, d_col)``; moves may use any of them."""


FILES: Final = "abcdefghi"
"""File letters, one per row; ``FILES[row]`` names that row."""


def square_name(square: Square) -> str:
    """Chess-style name of a playable square: file letter + rank (= column)."""
    if not is_playable(square):
        raise ValueError(f"({square.row},{square.col}) has no name: not a playable square")
    return f"{FILES[square.row]}{square.col}"


def parse_square_name(name: str) -> Square:
    """Inverse of :func:`square_name`, e.g. ``"c11"`` or ``"C11"`` -> ``Square(2, 11)``."""
    file, rank = name[:1].lower(), name[1:]
    if not file or file not in FILES or not rank.isdigit():
        raise ValueError(f"not a square name: {name!r}")
    square = Square(FILES.index(file), int(rank))
    if not is_playable(square):
        raise ValueError(f"not a playable square: {name!r}")
    return square


def lever_arm(col: int) -> float:
    """Signed distance of a column from the fulcrum (negative = BLUE's side)."""
    return col - FULCRUM_COL


def on_board(square: Square) -> bool:
    """Whether the square lies inside the 9 x 14 grid (peg columns included)."""
    return 0 <= square.row < ROWS and 0 <= square.col < COLS


def is_playable(square: Square) -> bool:
    """Whether a piece may stand on this square: on the board, not a peg column."""
    return on_board(square) and square.col not in PEG_COLUMN.values()


def mirror(square: Square) -> Square:
    """Reflect a square across the fulcrum, mapping BLUE's side onto ORANGE's."""
    return Square(square.row, LAST_COL - square.col)


_BLUE_SAFETY_ZONE: Final = (
    Square(1, 3),
    Square(2, 2), Square(2, 3),
    Square(3, 1), Square(3, 2), Square(3, 3),
    Square(4, 1), Square(4, 2), Square(4, 3),
    Square(5, 1), Square(5, 2), Square(5, 3),
    Square(6, 2), Square(6, 3),
    Square(7, 3),
)  # fmt: skip

SAFETY_ZONES: Final = MappingProxyType(
    {
        Player.BLUE: frozenset(_BLUE_SAFETY_ZONE),
        Player.ORANGE: frozenset(mirror(sq) for sq in _BLUE_SAFETY_ZONE),
    }
)
"""Each player's safety zone. Pieces standing in either zone cannot be captured."""


def in_any_safety_zone(square: Square) -> bool:
    """Whether the square belongs to either player's safety zone."""
    return any(square in zone for zone in SAFETY_ZONES.values())


def sorted_squares(squares: frozenset[Square]) -> list[Square]:
    """Squares in reading order (row, then column), for stable output."""
    return sorted(squares)


_BLUE_START: Final = (
    (PieceSize.LARGE, (Square(3, 1), Square(4, 1), Square(5, 1))),
    (PieceSize.MEDIUM, (Square(2, 2), Square(3, 2), Square(4, 2), Square(5, 2), Square(6, 2))),
    (
        PieceSize.SMALL,
        (
            Square(1, 3), Square(2, 3), Square(3, 3), Square(4, 3),
            Square(5, 3), Square(6, 3), Square(7, 3),
        ),
    ),
)  # fmt: skip


def starting_layout(player: Player) -> list[tuple[Square, PieceSize]]:
    """The starting squares and piece sizes for one player.

    BLUE's layout is defined directly (large, then medium, then small, each top
    to bottom); ORANGE's is its mirror image.
    """
    layout = [(sq, size) for size, squares in _BLUE_START for sq in squares]
    if player is Player.ORANGE:
        layout = [(mirror(sq), size) for sq, size in layout]
    return layout

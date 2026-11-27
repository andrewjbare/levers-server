"""Board geometry: squares, columns, the fulcrum, safety zones and the start.

Rules implemented here:

* The board has 9 rows (0..8, top to bottom) and 15 columns (0..14).
* Column 0 holds BLUE's scoring pegs and column 14 ORANGE's. Pieces may never
  enter a peg column, so only columns 1..13 are playable.
* The fulcrum sits under column 7; a square's lever arm is ``col - 7``
  (negative on BLUE's side, positive on ORANGE's).
* Each player has a 15-square safety zone on their own side. ORANGE's zone is
  the mirror image of BLUE's (``col -> 14 - col``).
* Each player starts with 3 large, 5 medium and 7 small pieces, filling their
  own safety zone exactly.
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
        return f"({self.row},{self.col})"


ROWS: Final = 9
COLS: Final = 15
FULCRUM_COL: Final = 7
LAST_COL: Final = COLS - 1

PEG_COLUMN: Final = MappingProxyType({Player.BLUE: 0, Player.ORANGE: LAST_COL})
"""The column holding each player's scoring pegs (never playable)."""

PEGS_PER_PLAYER: Final = ROWS
"""Each player starts with one scoring peg in every row of their peg column."""

DIRECTIONS: Final[tuple[tuple[int, int], ...]] = tuple(
    (d_row, d_col) for d_row in (-1, 0, 1) for d_col in (-1, 0, 1) if (d_row, d_col) != (0, 0)
)
"""The 8 compass directions as ``(d_row, d_col)``; moves may use any of them."""


def lever_arm(col: int) -> int:
    """Signed distance of a column from the fulcrum (negative = BLUE's side)."""
    return col - FULCRUM_COL


def on_board(square: Square) -> bool:
    """Whether the square lies inside the 9 x 15 grid (peg columns included)."""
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

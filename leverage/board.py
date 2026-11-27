"""The board: where every piece stands and how many scoring pegs remain.

The board is a plain container with cheap :meth:`Board.copy`, so the rules
modules (and a future AI) can try moves on scratch copies. It enforces only
basic consistency (no two pieces on one square, no pieces in peg columns);
the movement rules live in :mod:`leverage.moves`.
"""

from __future__ import annotations

from collections.abc import Iterator

from leverage.geometry import PEGS_PER_PLAYER, Square, is_playable, starting_layout
from leverage.pieces import Piece, Player


class Board:
    """Mapping from occupied squares to pieces, plus peg counts per player."""

    __slots__ = ("_pegs", "_pieces")

    def __init__(
        self,
        pieces: dict[Square, Piece] | None = None,
        pegs: dict[Player, int] | None = None,
    ) -> None:
        self._pieces: dict[Square, Piece] = {}
        for square, piece in (pieces or {}).items():
            self.place(square, piece)
        self._pegs: dict[Player, int] = dict.fromkeys(Player, 0)
        for player, count in (pegs or {}).items():
            if count < 0:
                raise ValueError("peg counts cannot be negative")
            self._pegs[player] = count

    @classmethod
    def initial(cls) -> Board:
        """The standard starting position.

        Piece ids are assigned BLUE first, then ORANGE, each in layout order
        (large, medium, small; top to bottom). Each player has 9 pegs.
        """
        board = cls(pegs=dict.fromkeys(Player, PEGS_PER_PLAYER))
        next_id = 0
        for player in Player:
            for square, size in starting_layout(player):
                board.place(square, Piece(next_id, player, size))
                next_id += 1
        return board

    def copy(self) -> Board:
        """An independent copy (pieces are immutable, so this is shallow)."""
        clone = Board.__new__(Board)
        clone._pieces = dict(self._pieces)
        clone._pegs = dict(self._pegs)
        return clone

    # Queries

    def piece_at(self, square: Square) -> Piece | None:
        """The piece on ``square``, or ``None`` if it is empty."""
        return self._pieces.get(square)

    def is_empty(self, square: Square) -> bool:
        """Whether no piece stands on ``square``."""
        return square not in self._pieces

    def pieces(self) -> Iterator[tuple[Square, Piece]]:
        """Every ``(square, piece)`` on the board."""
        return iter(self._pieces.items())

    def pieces_of(self, player: Player) -> list[tuple[Square, Piece]]:
        """Every ``(square, piece)`` belonging to ``player``."""
        return [(sq, p) for sq, p in self._pieces.items() if p.player is player]

    def pegs(self, player: Player) -> int:
        """How many scoring pegs ``player`` still has."""
        return self._pegs[player]

    # Mutations

    def place(self, square: Square, piece: Piece) -> None:
        """Put ``piece`` on an empty playable square (used for setup)."""
        if not is_playable(square):
            raise ValueError(f"{square} is not a playable square")
        if square in self._pieces:
            raise ValueError(f"{square} is already occupied")
        self._pieces[square] = piece

    def move_piece(self, origin: Square, destination: Square) -> Piece:
        """Move the piece on ``origin`` to the empty ``destination``."""
        piece = self.remove_piece(origin)
        self.place(destination, piece)
        return piece

    def remove_piece(self, square: Square) -> Piece:
        """Take the piece off ``square`` and return it."""
        try:
            return self._pieces.pop(square)
        except KeyError:
            raise ValueError(f"no piece on {square}") from None

    def remove_peg(self, player: Player) -> None:
        """Remove one of ``player``'s scoring pegs."""
        if self._pegs[player] == 0:
            raise ValueError(f"{player.label} has no pegs left")
        self._pegs[player] -= 1

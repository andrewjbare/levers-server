"""Players, piece sizes and the capture abilities that depend on size.

Rules implemented here:

* There are two players, BLUE and ORANGE; BLUE moves first.
* Each player has small, medium and large pieces.
* A LARGE piece can never capture (it is too heavy to jump "on" anyone).
* A SMALL piece can never be captured.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Player(StrEnum):
    """One of the two players. The value is the colour name used in JSON."""

    BLUE = "blue"
    ORANGE = "orange"

    @property
    def opponent(self) -> Player:
        """The other player."""
        return Player.ORANGE if self is Player.BLUE else Player.BLUE

    @property
    def label(self) -> str:
        """Capitalised name for human-readable messages, e.g. ``"Blue"``."""
        return self.value.capitalize()


class PieceSize(StrEnum):
    """The three piece sizes. The value is the name used in JSON."""

    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


def can_capture(size: PieceSize) -> bool:
    """Return whether a piece of this size captures when it jumps an enemy.

    Rule: small and medium pieces capture; large pieces never do.
    """
    return size is not PieceSize.LARGE


def is_capturable(size: PieceSize) -> bool:
    """Return whether a piece of this size can be captured by being jumped.

    Rule: medium and large pieces can be captured; small pieces never can.
    """
    return size is not PieceSize.SMALL


@dataclass(frozen=True, slots=True)
class Piece:
    """A single playing piece.

    ``id`` is stable for the whole game so a UI can animate a piece as it
    moves. Pieces are immutable; their position is stored by the board.
    """

    id: int
    player: Player
    size: PieceSize

    def describe(self) -> str:
        """Short description such as ``"orange medium"``."""
        return f"{self.player.value} {self.size.value}"

"""Move notation, modelled on algebraic chess notation.

A move is written as the squares its piece visits, separated by spaces (see
:func:`leverage.geometry.square_name` for square names)::

    C3 D4                    a single step
    C11 A9 xA7 C5 A3 A1      a jump chain; "x" marks the landing square of a
                             hop that captured the piece it jumped over

Suffixes, after another space:

* ``B`` / ``O`` -- the board tipped down on Blue's / Orange's side: once per
  scoring peg that player removed (``BB`` = two pegs), and once more if the
  side stayed down with no pegs left (which ends the game).
* ``#`` -- the move ended the game, attached to the last token (``E4 E3#``).

A player who has to pass is recorded as ``--``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from leverage.geometry import Square
from leverage.moves import Move, jumped_square
from leverage.pieces import Player

PASS = "--"
CAPTURE = "x"
GAME_OVER = "#"
TIPPED: dict[Player, str] = {Player.BLUE: "B", Player.ORANGE: "O"}
"""Letter recorded once for every scoring peg a player removes."""


def move_notation(
    move: Move,
    captured: Iterable[Square],
    sides_down: Sequence[Player],
    game_over: bool,
) -> str:
    """Write one move, e.g. ``"C11 A9 xA7 C5 B"``.

    ``sides_down`` lists, in order, the player whose side was down each time
    the board settled (one entry per peg removed, plus the tipped-out player).
    """
    captured_squares = set(captured)
    squares = [str(move.origin)]
    for here, there in zip(move.path, move.path[1:], strict=False):
        capture = jumped_square(here, there) in captured_squares
        squares.append(f"{CAPTURE if capture else ''}{there}")

    tokens = squares
    tipped = "".join(TIPPED[player] for player in sides_down)
    if tipped:
        tokens.append(tipped)
    if game_over:
        tokens[-1] += GAME_OVER  # attached, as in chess: "E4 E3#"
    return " ".join(tokens)

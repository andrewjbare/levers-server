"""The seesaw: torque, tilt, and losing scoring pegs when the board tips.

Rules implemented here:

* ``torque = sum(weight * (col - 6.5))`` over every piece and peg on the board.
* The board is level while ``|torque| <= tolerance``; otherwise the side with
  the larger torque is down (negative torque = BLUE's side down).
* After every move, while the board tilts toward a player, that player removes
  one scoring peg. The tolerance is never below half a peg's torque (see
  ``config``), so a removal cannot swing the board past level onto the other
  side. If it tilts toward a player with no pegs left, that player has
  tipped out and loses. Who made the move does not matter.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from leverage.board import Board
from leverage.config import GameConfig
from leverage.geometry import PEG_COLUMN, lever_arm
from leverage.pieces import Player


class Tilt(StrEnum):
    """Which side of the board is down. Values match the JSON ``tilt`` field."""

    LEVEL = "level"
    BLUE = "blue"
    ORANGE = "orange"

    @property
    def down_player(self) -> Player | None:
        """The player whose side is down, or ``None`` when level."""
        match self:
            case Tilt.LEVEL:
                return None
            case Tilt.BLUE:
                return Player.BLUE
            case Tilt.ORANGE:
                return Player.ORANGE


def torque(board: Board, config: GameConfig) -> float:
    """Net turning force about the fulcrum (negative = BLUE's side heavier)."""
    piece_torque = sum(
        config.weight_of(piece.size) * lever_arm(square.col) for square, piece in board.pieces()
    )
    pegs = sum(board.pegs(player) * peg_torque(player, config) for player in Player)
    return float(piece_torque + pegs)


def classify_tilt(torque_value: float, tolerance: float) -> Tilt:
    """Classify a torque as level or as one side being down."""
    if torque_value < -tolerance:
        return Tilt.BLUE
    if torque_value > tolerance:
        return Tilt.ORANGE
    return Tilt.LEVEL


def tilt(board: Board, config: GameConfig) -> Tilt:
    """Current tilt of the board."""
    return classify_tilt(torque(board, config), config.tolerance)


@dataclass(frozen=True, slots=True)
class TiltResolution:
    """What happened while the board settled after a move.

    ``pegs_removed`` lists the owner of each removed peg in removal order.
    ``tipped_out`` is the player whose side stayed down with no pegs left.
    """

    pegs_removed: tuple[Player, ...] = ()
    tipped_out: Player | None = None


def peg_torque(player: Player, config: GameConfig) -> float:
    """Torque contributed by one of ``player``'s scoring pegs."""
    return config.peg_weight * lever_arm(PEG_COLUMN[player])


def settle(
    torque_value: float, pegs: Mapping[Player, int], config: GameConfig
) -> tuple[float, TiltResolution]:
    """Work out how the board settles, without touching a board.

    Starting from ``torque_value`` with ``pegs`` scoring pegs per player,
    remove pegs from the low side one at a time until the board is level or
    the low side has none left (that player has tipped out). Returns the
    settled torque and what happened. The low side is re-checked before every
    removal as a safeguard, although the minimum tolerance means one removal
    never tips the board onto the other side.
    """
    remaining = dict(pegs)
    removed: list[Player] = []
    while (down := classify_tilt(torque_value, config.tolerance).down_player) is not None:
        if remaining[down] == 0:
            return torque_value, TiltResolution(tuple(removed), tipped_out=down)
        remaining[down] -= 1
        torque_value -= peg_torque(down, config)
        removed.append(down)
    return torque_value, TiltResolution(tuple(removed))


def resolve_tilt(board: Board, config: GameConfig) -> TiltResolution:
    """Remove pegs from the low side, one at a time, until the board is level.

    Mutates ``board``; see :func:`settle` for the rule. Stops with
    ``tipped_out`` set if the low side has no pegs left to give.
    """
    pegs = {player: board.pegs(player) for player in Player}
    _, resolution = settle(torque(board, config), pegs, config)
    for player in resolution.pegs_removed:
        board.remove_peg(player)
    return resolution

"""Tunable game parameters: object weights and the balance tolerance.

Rules implemented here:

* Every piece and scoring peg has a weight (defaults: small 1.0, medium 1.5,
  large 2.0, peg 1.0).
* The board counts as level while ``|torque| <= tolerance``. The tolerance is
  the board's imbalance sensitivity (lower = more sensitive); it is chosen
  when a game starts and stays fixed. The default is 7.0.
* The tolerance may not be lower than half the torque of one scoring peg
  (3.25 with the default peg weight). Removing a peg shifts the torque by one
  peg's worth, so below that minimum a removal could swing the board past
  level onto the other side, and the two players would shed pegs alternately
  until one ran out.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

from leverage.geometry import PEG_COLUMN, lever_arm
from leverage.pieces import PieceSize, Player

DEFAULT_TOLERANCE = 7.0

PEG_LEVER_ARM = abs(lever_arm(PEG_COLUMN[Player.BLUE]))
"""Distance of every scoring peg from the fulcrum (the same for both players)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class GameConfig:
    """Weights and tolerance used by the balance rules.

    Example: ``GameConfig(tolerance=5.0)``. Raises ``ValueError`` for a weight
    that is not a positive finite number or a tolerance that is negative or
    not a finite number, or a tolerance below ``min_tolerance``, or a turn
    limit that is not a positive whole number.
    """

    small_weight: float = 1.0
    medium_weight: float = 1.5
    large_weight: float = 2.0
    peg_weight: float = 1.0
    tolerance: float = DEFAULT_TOLERANCE
    turn_limit: int | None = None
    """End the game once this many turns have been played (None = no limit).

    A game that reaches it is decided on scoring pegs: more pegs wins, equal
    pegs is a draw. Not in the rulebook; it stops endless games between
    players who can no longer make progress.
    """

    def __post_init__(self) -> None:
        if self.turn_limit is not None and (
            isinstance(self.turn_limit, bool)
            or not isinstance(self.turn_limit, int)
            or self.turn_limit < 1
        ):
            raise ValueError(f"turn_limit must be a positive whole number, got {self.turn_limit!r}")
        for spec in fields(self):
            if spec.name == "turn_limit":
                continue
            value: object = getattr(self, spec.name)
            if (
                isinstance(value, bool)
                or not isinstance(value, int | float)
                or not math.isfinite(value)
            ):
                raise ValueError(f"{spec.name} must be a finite number, got {value!r}")
            if spec.name != "tolerance" and value <= 0:
                raise ValueError(f"{spec.name} must be positive, got {value!r}")
            object.__setattr__(self, spec.name, float(value))
        if self.tolerance < self.min_tolerance:
            raise ValueError(
                f"tolerance must be at least {self.min_tolerance:g} "
                f"(half of one peg's torque), got {self.tolerance:g}"
            )

    @property
    def min_tolerance(self) -> float:
        """Lowest allowed tolerance: half the torque of one scoring peg."""
        return self.peg_weight * PEG_LEVER_ARM / 2

    def weight_of(self, size: PieceSize) -> float:
        """Weight of a piece of the given size."""
        match size:
            case PieceSize.SMALL:
                return self.small_weight
            case PieceSize.MEDIUM:
                return self.medium_weight
            case PieceSize.LARGE:
                return self.large_weight

    def weights_dict(self) -> dict[str, float]:
        """Weights keyed by JSON name: ``small``, ``medium``, ``large``, ``peg``."""
        weights = {size.value: self.weight_of(size) for size in PieceSize}
        weights["peg"] = self.peg_weight
        return weights

"""Game configuration: weights and tolerance."""

import math

import pytest

from leverage.config import GameConfig
from leverage.pieces import PieceSize


def test_defaults() -> None:
    config = GameConfig()
    assert config.weights_dict() == {"small": 1.0, "medium": 1.5, "large": 2.0, "peg": 1.0}
    assert config.tolerance == 7.0
    assert config.weight_of(PieceSize.LARGE) == 2.0


def test_custom_tolerance_is_independent_of_peg_weight() -> None:
    assert GameConfig(tolerance=12.5).tolerance == 12.5
    assert GameConfig(tolerance=3.5).tolerance == 3.5
    assert GameConfig(peg_weight=1.5).tolerance == 7.0


@pytest.mark.parametrize("bad", [-0.1, 0.0, 3.24, math.nan, math.inf])
def test_invalid_tolerance_rejected(bad: float) -> None:
    with pytest.raises(ValueError, match="tolerance"):
        GameConfig(tolerance=bad)


def test_minimum_tolerance_is_half_a_pegs_torque() -> None:
    assert GameConfig().min_tolerance == 3.25  # one peg is 1.0 * 6.5 from the fulcrum
    assert GameConfig(peg_weight=2.0, tolerance=7.0).min_tolerance == 6.5
    with pytest.raises(ValueError, match=r"at least 6\.5"):
        GameConfig(peg_weight=2.0, tolerance=6.0)


def test_non_positive_weight_rejected() -> None:
    with pytest.raises(ValueError, match="small_weight"):
        GameConfig(small_weight=0)


def test_config_is_frozen() -> None:
    config = GameConfig()
    with pytest.raises(AttributeError):
        config.tolerance = 1.0  # type: ignore[misc]


@pytest.mark.parametrize("bad", [0, -3, 2.5, True])
def test_invalid_turn_limit_rejected(bad: object) -> None:
    with pytest.raises(ValueError, match="turn_limit"):
        GameConfig(turn_limit=bad)  # type: ignore[arg-type]


def test_turn_limit_defaults_to_none() -> None:
    assert GameConfig().turn_limit is None
    assert GameConfig(turn_limit=50).turn_limit == 50

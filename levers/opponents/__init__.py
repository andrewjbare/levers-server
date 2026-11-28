"""Computer opponents for Levers.

Each algorithm lives in its own module (``invader``, ``deep_search``,
``lookahead``, ``max_torque``, ``advancer``, ``random_mover``) and is listed in ``registry``::

    from levers.opponents import create_opponent

    opponent = create_opponent("max_torque", seed=1)
    game.apply_move(opponent.choose_move(game))
"""

from levers.opponents.base import Opponent
from levers.opponents.registry import OPPONENTS, create_opponent, describe_opponents

__all__ = ["OPPONENTS", "Opponent", "create_opponent", "describe_opponents"]

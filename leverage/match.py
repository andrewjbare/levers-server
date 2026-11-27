"""Play computer opponents against each other without a user interface.

A single game is played with :func:`play_match`. Because two opponents that
never look ahead can shuffle back and forth forever, every match has a turn
limit; a game that reaches it is decided on scoring pegs (more pegs wins,
equal is a draw), the same tie-break the rules use when the game ends early.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from leverage.config import GameConfig
from leverage.game import Game
from leverage.opponents.base import Opponent
from leverage.pieces import Player

DEFAULT_TURN_LIMIT = 400


@dataclass(frozen=True, slots=True)
class MatchResult:
    """How a finished match ended."""

    winner: Player | None
    """The winning colour, or None for a draw."""

    reason: str
    turns: int
    pegs: Mapping[Player, int]


def play_match(
    blue: Opponent,
    orange: Opponent,
    config: GameConfig | None = None,
    turn_limit: int = DEFAULT_TURN_LIMIT,
) -> MatchResult:
    """Play one game between two computer opponents and report the result."""
    game = Game(config)
    players: dict[Player, Opponent] = {Player.BLUE: blue, Player.ORANGE: orange}

    while not game.is_over and game.turn_number <= turn_limit:
        opponent = players[game.current_player]
        game.apply_move(opponent.choose_move(game))

    board = game.board
    pegs = {player: board.pegs(player) for player in Player}
    if game.is_over:
        return MatchResult(game.winner, game.end_reason or "", game.turn_number, pegs)
    return MatchResult(
        _more_pegs(pegs), f"turn limit of {turn_limit} reached", game.turn_number, pegs
    )


def _more_pegs(pegs: Mapping[Player, int]) -> Player | None:
    """The player with more scoring pegs, or None if they are level."""
    if pegs[Player.BLUE] == pegs[Player.ORANGE]:
        return None
    return max(Player, key=lambda player: pegs[player])

"""Lookahead: pick the move whose worst-case reply leaves it best off.

How it chooses:

1. For each of its legal moves, play the move on a copy of the game.
2. Then try every reply the opponent could make, and score the position after
   each one (see "Scoring" below). Assume the opponent picks the reply that is
   worst for us, so the move is worth its *worst* reply score.
3. Play the move with the best worst-case score; break ties at random.

A move that wins outright is worth a win without looking at replies, and a
reply that wins for the opponent is worth a loss. This is a one-move lookahead
(a two-ply minimax): it sees one reply, never the move after that.

Scoring a position for the player who is choosing:

* a win is worth ``WIN``, a loss ``-WIN``, a draw 0;
* otherwise each scoring peg we have more than the opponent is worth
  ``PEG_VALUE``, plus the torque currently pushing the opponent's side down
  (the board has already settled, so this is at most the tolerance).

``PEG_VALUE`` is larger than any settled torque, so the opponent losing a peg
always outweighs a better balance.
"""

from __future__ import annotations

from leverage.balance import resolve_tilt, torque
from leverage.board import Board
from leverage.config import GameConfig
from leverage.game import Game, has_invaded
from leverage.moves import LegalMove, Move, apply_path
from leverage.opponents.base import Opponent
from leverage.opponents.scoring import downhill_sign, pick_best
from leverage.pieces import Player

WIN = 1_000_000.0
"""Score of a won game (a lost game scores minus this)."""

PEG_VALUE = 10.0
"""Score of one scoring peg of advantage. Must exceed the largest settled torque."""


class LookaheadOpponent(Opponent):
    """Two-ply minimax: maximise the score after the opponent's best reply."""

    key = "lookahead"
    name = "Lookahead"
    description = "Considers every reply and plays the move whose worst reply is least bad."

    def choose_move(self, game: Game) -> Move:
        """Return the move with the best worst-case score."""
        me = game.current_player

        def worst_case(legal: LegalMove) -> float:
            after_mine = game.copy()
            after_mine.apply_move(legal.move)
            if after_mine.is_over or after_mine.current_player is me:
                # Game over, or the opponent has no reply and must pass.
                return game_score(after_mine, me)
            replies = after_mine.legal_move_outcomes()
            return min(score_after_reply(after_mine, reply, me) for reply in replies)

        return pick_best(game.legal_move_outcomes(), worst_case, self.rng).move


def game_score(game: Game, me: Player) -> float:
    """Score of a whole game position for ``me``."""
    if game.is_draw:
        return 0.0
    if game.winner is not None:
        return WIN if game.winner is me else -WIN
    return position_score(game.board, game.config, me)


def score_after_reply(game: Game, reply: LegalMove, me: Player) -> float:
    """Score for ``me`` after the opponent (to move in ``game``) plays ``reply``.

    Works on a copy of the board, applying the same steps as
    :meth:`Game.apply_move` (move, settle the tilt, check for a win) but
    without generating our next moves, which keeps the search fast.
    """
    replier = game.current_player
    board = game.board  # already a copy
    apply_path(board, replier, reply.move)
    resolution = resolve_tilt(board, game.config)

    if resolution.tipped_out is not None:
        return -WIN if resolution.tipped_out is me else WIN
    if has_invaded(board, replier):
        pegs_ahead = board.pegs(me) - board.pegs(replier)
        return WIN if pegs_ahead > 0 else -WIN if pegs_ahead < 0 else 0.0
    return position_score(board, game.config, me)


def position_score(board: Board, config: GameConfig, me: Player) -> float:
    """Peg advantage (in ``PEG_VALUE`` units) plus torque pushing the opponent down."""
    pegs_ahead = board.pegs(me) - board.pegs(me.opponent)
    return PEG_VALUE * pegs_ahead + downhill_sign(me) * torque(board, config)

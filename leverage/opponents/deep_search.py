"""Deep Search: look several moves ahead within a time limit.

This is Lookahead taken further. Lookahead tries every move and every reply
(two moves deep). Deep Search uses the classic game-tree search used by
chess programs to go deeper in the same time:

1. **Minimax.** Our move, then the opponent's best reply, then our best
   answer, and so on, scoring the position at the end of each line with the
   same score Lookahead uses: 10 per scoring peg ahead plus the torque
   pushing the opponent's side down, or a win/loss.
2. **Alpha-beta pruning.** As soon as one reply shows a move is worse than a
   move already found, the rest of that move's replies are skipped. Trying
   the most promising moves first (captures and big shifts of weight toward
   the opponent) makes this cut away most of the tree.
3. **Iterative deepening, even depths only.** It searches 2 moves deep, then
   4, then 6 ... until ``TIME_LIMIT`` runs out, and plays the best move from
   the deepest search it finished. Each pass tries the previous pass's best
   move first. Even depths mean every line ends after the *opponent's*
   reply: a line that ended on our own move would never see the answer to
   it, which made an earlier version play over-optimistically. (A 1-move
   search runs first only as a fallback in case depth 2 cannot finish.)
4. **Look past volatile endings.** If a line would end on a move that
   captures or makes a side lose a peg, the search goes one move further so
   the reply to it is seen (at most ``MAX_EXTENSIONS`` times per line).
5. **Cheap leaves.** At the last level it does not play moves on a board. A
   move changes the torque by the mover's weight times how far it travels,
   minus what it captures, so the new torque and how the board settles are
   worked out directly. That is what makes the extra depth affordable.

Among equally good moves it picks at random. Quicker wins (and slower
losses) score slightly better, so it finishes a won game instead of
wandering.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from leverage.balance import settle
from leverage.board import Board
from leverage.config import GameConfig
from leverage.game import Game, has_invaded
from leverage.geometry import SAFETY_ZONES
from leverage.moves import LegalMove, Move, apply_path, legal_moves
from leverage.opponents.base import Opponent
from leverage.opponents.scoring import WIN, downhill_sign, score_for, torque_change
from leverage.pieces import Player

TIME_LIMIT = 1.0
"""Seconds of thinking per move."""

DEPTHS = (1, 2, 4, 6, 8)
"""Search depths in moves, tried in order while time lasts. 1 is only a fallback."""

MAX_EXTENSIONS = 1
"""How many extra moves one line may get for ending on a capture or peg loss."""


class _OutOfTimeError(Exception):
    """Raised inside the search when the time limit is reached."""


Features = dict[Player, float]
"""Extra per-player numbers a subclass tracks through the search (none here)."""


@dataclass
class SearchPosition:
    """What the search needs to know about a position."""

    board: Board
    torque: float
    to_move: Player
    features: Features = field(default_factory=dict)

    def pegs(self) -> dict[Player, int]:
        return {player: self.board.pegs(player) for player in Player}


class DeepSearchOpponent(Opponent):
    """Alpha-beta minimax with iterative deepening under a time limit."""

    key = "deep_search"
    name = "Deep Search"
    description = "Searches 2-4+ moves ahead (alpha-beta, about a second per move)."

    time_limit: float = TIME_LIMIT
    depth_reached: int = 0
    """How deep the last completed search went (for reporting)."""

    _deadline: float
    _config: GameConfig

    def choose_move(self, game: Game) -> Move:
        """Return the best move found by the deepest search finished in time."""
        self._deadline = time.monotonic() + self.time_limit
        self._config = game.config
        root = SearchPosition(
            game.board, game.torque(), game.current_player, self._root_features(game)
        )

        candidates = game.legal_move_outcomes()
        self.rng.shuffle(candidates)  # so ties are broken at random
        candidates = self._order(root, candidates)
        best = candidates[0]

        self.depth_reached = 0
        for depth in DEPTHS:
            try:
                best, score = self._search_root(root, candidates, depth)
            except _OutOfTimeError:
                break
            self.depth_reached = depth
            candidates.remove(best)  # next pass tries this move first
            candidates.insert(0, best)
            if abs(score) >= WIN / 2:  # a forced win or loss: no need to look deeper
                break
        return best.move

    # The search

    def _search_root(
        self, root: SearchPosition, candidates: list[LegalMove], depth: int
    ) -> tuple[LegalMove, float]:
        """Best root move and its score when searching ``depth`` moves deep."""
        best, best_score = candidates[0], -float("inf")
        alpha = -float("inf")
        for legal in candidates:
            score = self._score_move(
                root, legal, depth, alpha, float("inf"), ply=1, extensions=MAX_EXTENSIONS
            )
            if score > best_score:
                best, best_score = legal, score
                alpha = max(alpha, score)
        return best, best_score

    def _negamax(
        self, node: SearchPosition, depth: int, alpha: float, beta: float, ply: int, extensions: int
    ) -> float:
        """Score of ``node`` for the player to move, searching ``depth`` more moves."""
        if time.monotonic() > self._deadline:
            raise _OutOfTimeError
        moves = legal_moves(node.board, node.to_move)
        if not moves:  # has to pass; rare, so just score the position as it stands
            return self._evaluate(node.to_move, node.pegs(), node.torque, node.features)
        best = -float("inf")
        for legal in self._order(node, moves):
            score = self._score_move(node, legal, depth, alpha, beta, ply, extensions)
            best = max(best, score)
            alpha = max(alpha, score)
            if alpha >= beta:
                break  # the opponent would never allow this line
        return best

    def _score_move(
        self,
        node: SearchPosition,
        legal: LegalMove,
        depth: int,
        alpha: float,
        beta: float,
        ply: int,
        extensions: int,
    ) -> float:
        """Score of playing ``legal`` from ``node``, for the player making it.

        ``depth`` counts this move; ``extensions`` is how many extra moves
        this line may still get for ending on a volatile move.
        """
        mover = node.to_move
        new_torque, resolution = settle(
            node.torque + torque_change(node.board, legal, self._config),
            node.pegs(),
            self._config,
        )
        if resolution.tipped_out is not None:
            return _win_or_loss(resolution.tipped_out is not mover, ply)

        pegs = node.pegs()
        for player in resolution.pegs_removed:
            pegs[player] -= 1

        remaining = depth - 1
        volatile = bool(legal.captures) or bool(resolution.pegs_removed)
        if remaining == 0 and volatile and extensions > 0:
            remaining, extensions = 1, extensions - 1  # let the opponent answer it

        features = self._features_after(node, legal)
        might_invade = legal.move.destination in SAFETY_ZONES[mover.opponent]
        if remaining == 0 and not might_invade:
            return self._evaluate(mover, pegs, new_torque, features)  # leaf: no board needed

        board = node.board.copy()
        apply_path(board, mover, legal.move)
        for player in resolution.pegs_removed:
            board.remove_peg(player)
        if might_invade and has_invaded(board, mover):
            ahead = pegs[mover] - pegs[mover.opponent]
            return 0.0 if ahead == 0 else _win_or_loss(ahead > 0, ply)
        if remaining == 0:
            return self._evaluate(mover, pegs, new_torque, features)

        child = SearchPosition(board, new_torque, mover.opponent, features)
        return -self._negamax(child, remaining, -beta, -alpha, ply + 1, extensions)

    # Hooks for variants (see invader.py). Deep Search itself tracks no
    # features and scores positions exactly like Lookahead.

    def _root_features(self, game: Game) -> Features:
        """Features of the position the search starts from."""
        return {}

    def _features_after(self, node: SearchPosition, legal: LegalMove) -> Features:
        """Features after ``legal`` is played from ``node`` (worked out without a board)."""
        return node.features

    def _evaluate(
        self, player: Player, pegs: dict[Player, int], settled_torque: float, features: Features
    ) -> float:
        """Score of an unfinished position for ``player``."""
        return score_for(player, pegs, settled_torque)

    # Move ordering

    def _order(self, node: SearchPosition, moves: list[LegalMove]) -> list[LegalMove]:
        """Most promising first: the biggest push toward the opponent, captures included."""
        sign = downhill_sign(node.to_move)
        return sorted(
            moves,
            key=lambda legal: sign * torque_change(node.board, legal, self._config),
            reverse=True,
        )


def _win_or_loss(won: bool, ply: int) -> float:
    """A win or loss found ``ply`` moves ahead; nearer wins score higher."""
    return WIN - ply if won else -(WIN - ply)

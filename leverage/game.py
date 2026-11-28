"""The game: whose turn it is, applying moves, and deciding when it ends.

Rules implemented here (in the order :meth:`Game.apply_move` applies them):

1. The current player moves one of their own pieces (see :mod:`leverage.moves`);
   captures happen mid-chain.
2. The board settles: pegs are removed from the low side until it is level
   (see :mod:`leverage.balance`).
3. **Tipped out:** if the board still tilts toward a player with no pegs left,
   that player loses.
4. **Invasion:** if every remaining piece of the player who just moved stands in
   the opponent's safety zone, the game ends. The player with more pegs wins;
   equal pegs is a draw.
5. Otherwise the turn passes. A player with no legal move passes; if neither
   player can move, the game ends and the player with more pegs wins (draw if
   equal).

No move may be made once the game is over.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, NamedTuple

from leverage.balance import TiltResolution, classify_tilt, resolve_tilt
from leverage.balance import torque as board_torque
from leverage.board import Board
from leverage.config import GameConfig
from leverage.errors import IllegalMoveError
from leverage.geometry import (
    COLS,
    FULCRUM_COL,
    PEG_COLUMN,
    ROWS,
    SAFETY_ZONES,
    Square,
    sorted_squares,
)
from leverage.moves import (
    Capture,
    LegalMove,
    Move,
    PartialMove,
    apply_path,
    continuations,
    legal_moves,
)
from leverage.notation import PASS, move_notation
from leverage.pieces import PieceSize, Player

DRAW = "draw"
"""Value of the JSON ``winner`` field when the game is drawn."""


class HistoryEntry(NamedTuple):
    """One half-move in the game record."""

    player: Player
    notation: str
    """The move in notation (see :mod:`leverage.notation`), or ``"--"`` for a pass."""
    torque_before_pegs: float | None
    """Torque right after the move, before any scoring pegs came off (None for a pass).

    The official torque afterwards is always within the tolerance; this shows
    how hard the move actually pushed.
    """


@dataclass(frozen=True, slots=True)
class MoveResult:
    """Everything that happened as a consequence of one move.

    ``pegs_removed`` lists the owner of each removed peg in removal order.
    ``passed`` is the player who had to pass afterwards, if any.
    ``winner`` is ``None`` while the game continues or when it is drawn.
    """

    move: Move
    player: Player
    captures: tuple[Capture, ...]
    pegs_removed: tuple[Player, ...]
    passed: Player | None
    events: tuple[str, ...]
    game_over: bool
    winner: Player | None
    is_draw: bool


def has_invaded(board: Board, player: Player) -> bool:
    """Whether every remaining piece of ``player`` stands in the opponent's safety zone."""
    zone = SAFETY_ZONES[player.opponent]
    pieces = board.pieces_of(player)
    return bool(pieces) and all(square in zone for square, _ in pieces)


class Game:
    """A game of Leverage in progress.

    ``board`` and ``current_player`` may be given to start from a custom
    position (useful for tests and puzzles); by default the standard opening
    is used and BLUE moves first.
    """

    def __init__(
        self,
        config: GameConfig | None = None,
        *,
        board: Board | None = None,
        current_player: Player = Player.BLUE,
    ) -> None:
        self.config = config or GameConfig()
        self._board = board.copy() if board is not None else Board.initial()
        self.current_player = current_player
        self.turn_number = 1
        self.winner: Player | None = None
        self.is_draw = False
        self.end_reason: str | None = None
        self.last_events: list[str] = []
        self.captured: dict[Player, list[PieceSize]] = {player: [] for player in Player}
        """Sizes of each player's pieces that have been captured, in order."""
        self.pegs_lost: dict[Player, int] = dict.fromkeys(Player, 0)
        """How many scoring pegs each player has removed so far."""
        self.history: list[HistoryEntry] = []
        """Every half-move so far, oldest first; passes are recorded as ``"--"``."""
        self.last_move: LegalMove | None = None
        """The most recent move and what it captured (None before the first move)."""
        self._legal_cache: list[LegalMove] | None = None

    def copy(self) -> Game:
        """An independent copy of the whole game state (e.g. for an AI search)."""
        clone = Game.__new__(Game)
        clone.config = self.config
        clone._board = self._board.copy()
        clone.current_player = self.current_player
        clone.turn_number = self.turn_number
        clone.winner = self.winner
        clone.is_draw = self.is_draw
        clone.end_reason = self.end_reason
        clone.last_events = list(self.last_events)
        clone.captured = {player: list(sizes) for player, sizes in self.captured.items()}
        clone.pegs_lost = dict(self.pegs_lost)
        clone.history = list(self.history)
        clone.last_move = self.last_move
        clone._legal_cache = self._legal_cache
        return clone

    # Queries

    @property
    def board(self) -> Board:
        """A copy of the current board (changing it does not affect the game)."""
        return self._board.copy()

    @property
    def is_over(self) -> bool:
        """Whether the game has ended (with a winner or a draw)."""
        return self.winner is not None or self.is_draw

    def torque(self) -> float:
        """Current torque on the board (negative = BLUE's side heavier)."""
        return board_torque(self._board, self.config)

    def legal_move_outcomes(self) -> list[LegalMove]:
        """Legal moves for the current player, each with the squares it captures.

        Empty once the game is over.
        """
        if self.is_over:
            return []
        if self._legal_cache is None:
            self._legal_cache = legal_moves(self._board, self.current_player)
        return list(self._legal_cache)

    def legal_moves(self) -> list[Move]:
        """One representative move per distinct outcome for the current player."""
        return [legal.move for legal in self.legal_move_outcomes()]

    def continuations(self, path: tuple[Square, ...]) -> PartialMove:
        """Where the current player's move begun along ``path`` can go next.

        Use this to build a move one hop at a time: unlike :meth:`legal_moves`
        it reaches every legal jump chain, not one path per outcome. Raises
        :class:`IllegalMoveError` if the game is over or ``path`` is illegal.
        """
        if self.is_over:
            raise IllegalMoveError("the game is over")
        return continuations(self._board, self.current_player, path)

    # Playing

    def apply_move(self, move: Move) -> MoveResult:
        """Play ``move`` for the current player and resolve all its consequences.

        Raises :class:`IllegalMoveError` (and leaves the game unchanged) if the
        move is illegal or the game is already over.
        """
        if self.is_over:
            raise IllegalMoveError("the game is over")
        mover = self.current_player
        working = self._board.copy()
        captures = apply_path(working, mover, move)  # raises before we commit
        moved_piece = working.piece_at(move.destination)
        assert moved_piece is not None

        self._board = working
        self._legal_cache = None
        events = [f"{mover.label} moved {moved_piece.size.value} {move}"]
        events += [f"{mover.label} captured {c.piece.describe()} at {c.square}" for c in captures]

        torque_before_pegs = self.torque()
        resolution = resolve_tilt(self._board, self.config)
        events += self._peg_events(resolution)
        for capture in captures:
            self.captured[capture.piece.player].append(capture.piece.size)
        for player in resolution.pegs_removed:
            self.pegs_lost[player] += 1

        passed = self._finish_turn(mover, resolution, events)
        self.last_events = events
        captured_squares = [capture.square for capture in captures]
        sides_down = list(resolution.pegs_removed)
        if resolution.tipped_out is not None:
            sides_down.append(resolution.tipped_out)  # down with no peg left to remove
        notation = move_notation(move, captured_squares, sides_down, self.is_over)
        self.history.append(HistoryEntry(mover, notation, torque_before_pegs))
        self.last_move = LegalMove(move, tuple(captured_squares))
        if passed is not None:
            self.history.append(HistoryEntry(passed, PASS, None))
        return MoveResult(
            move=move,
            player=mover,
            captures=captures,
            pegs_removed=resolution.pegs_removed,
            passed=passed,
            events=tuple(events),
            game_over=self.is_over,
            winner=self.winner,
            is_draw=self.is_draw,
        )

    def _peg_events(self, resolution: TiltResolution) -> list[str]:
        """Describe pegs removed while the board settled."""
        remaining = {player: self._board.pegs(player) for player in Player}
        for player in resolution.pegs_removed:
            remaining[player] += 1  # rewind to the count before the removals
        events = []
        for player in resolution.pegs_removed:
            remaining[player] -= 1
            events.append(
                f"{player.label}'s side is down: {player.label} removes a peg "
                f"({remaining[player]} left)"
            )
        return events

    def _finish_turn(
        self, mover: Player, resolution: TiltResolution, events: list[str]
    ) -> Player | None:
        """Apply the end-of-game checks in rule order, then hand over the turn.

        Returns the player who had to pass, if any.
        """
        if resolution.tipped_out is not None:
            loser = resolution.tipped_out
            self._end(
                loser.opponent,
                f"{loser.label}'s side is down with no pegs left: {loser.label} tipped out",
                events,
            )
            return None

        if has_invaded(self._board, mover):
            self._end_on_pegs(f"{mover.label} invaded {mover.opponent.label}'s safety zone", events)
            return None

        self.turn_number += 1
        self.current_player = mover.opponent
        if self._past_turn_limit(events) or self.legal_move_outcomes():
            return None

        passer = self.current_player
        events.append(f"{passer.label} has no legal move and passes")
        self.turn_number += 1
        self.current_player = mover
        self._legal_cache = None
        if self._past_turn_limit(events):
            return passer
        if not self.legal_move_outcomes():
            self._end_on_pegs("Neither player can move", events)
        return passer

    def _past_turn_limit(self, events: list[str]) -> bool:
        """End the game on pegs if the configured turn limit has been passed."""
        limit = self.config.turn_limit
        if limit is None or self.turn_number <= limit:
            return False
        self._end_on_pegs(f"Turn limit of {limit} reached", events)
        return True

    def _end_on_pegs(self, reason: str, events: list[str]) -> None:
        """End the game in favour of the player with more pegs (draw if equal)."""
        blue, orange = self._board.pegs(Player.BLUE), self._board.pegs(Player.ORANGE)
        if blue == orange:
            self._end(None, f"{reason}; pegs are equal ({blue}-{orange}): draw", events)
            return
        winner = Player.BLUE if blue > orange else Player.ORANGE
        self._end(winner, f"{reason}; {winner.label} has more pegs ({blue}-{orange})", events)

    def _end(self, winner: Player | None, reason: str, events: list[str]) -> None:
        """Record the end of the game; ``winner=None`` means a draw."""
        self.winner = winner
        self.is_draw = winner is None
        self.end_reason = reason
        self._legal_cache = []
        events.append(f"Game over: {reason}")

    # Serialisation

    def _winner_name(self) -> str | None:
        """JSON ``winner``: ``"blue"``, ``"orange"``, ``"draw"`` or ``None``."""
        if self.is_draw:
            return DRAW
        return self.winner.value if self.winner is not None else None

    def to_dict(self) -> dict[str, Any]:
        """JSON-serialisable snapshot following the schema in docs/DESIGN.md."""
        current_torque = self.torque()
        pieces = sorted(self._board.pieces(), key=lambda item: item[1].id)
        return {
            "rows": ROWS,
            "cols": COLS,
            "fulcrum_col": FULCRUM_COL,
            "peg_cols": {player.value: col for player, col in PEG_COLUMN.items()},
            "safety_zones": {
                player.value: [[sq.row, sq.col] for sq in sorted_squares(zone)]
                for player, zone in SAFETY_ZONES.items()
            },
            "weights": self.config.weights_dict(),
            "tolerance": self.config.tolerance,
            "turn_limit": self.config.turn_limit,
            "min_tolerance": self.config.min_tolerance,
            "pieces": [
                {
                    "id": piece.id,
                    "player": piece.player.value,
                    "size": piece.size.value,
                    "row": square.row,
                    "col": square.col,
                }
                for square, piece in pieces
            ],
            "pegs": {player.value: self._board.pegs(player) for player in Player},
            "captured": {
                player.value: [size.value for size in sizes]
                for player, sizes in self.captured.items()
            },
            "pegs_lost": {player.value: count for player, count in self.pegs_lost.items()},
            "history": [
                {
                    "player": entry.player.value,
                    "notation": entry.notation,
                    "torque_before_pegs": entry.torque_before_pegs,
                }
                for entry in self.history
            ],
            "last_move": self.last_move.to_dict() if self.last_move else None,
            "torque": current_torque,
            "tilt": classify_tilt(current_torque, self.config.tolerance).value,
            "current_player": self.current_player.value,
            "turn_number": self.turn_number,
            "game_over": self.is_over,
            "winner": self._winner_name(),
            "end_reason": self.end_reason,
            "last_events": list(self.last_events),
            "legal_moves": [legal.to_dict() for legal in self.legal_move_outcomes()],
        }

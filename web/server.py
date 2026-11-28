"""Standard-library HTTP server for a single in-memory game of Leverage.

Run from the repository root::

    python -m web.server [--port 8000]

Endpoints (see ``docs/DESIGN.md``):

- ``GET /``            -> ``web/static/index.html``
- ``GET /api/state``   -> current snapshot
- ``POST /api/move``   -> apply ``{"path": [[r, c], ...]}``; snapshot or 400
- ``POST /api/computer-move`` -> let the computer play the current turn
- ``POST /api/continuations`` -> ``{"path": [...]}`` -> next squares for a move in progress
- ``POST /api/undo``     -> take back the last move (and a computer's reply)
- ``POST /api/position`` -> ``{"ply": n}`` -> read-only snapshot after ``n`` moves
- ``POST /api/settings`` -> ``{"turn_limit": n | null}`` -> change the turn limit
- ``POST /api/new``    -> fresh game; optional ``{"tolerance", "blue", "orange"}``

Each colour is controlled by a human or a computer opponent (see
``leverage.opponents``). Snapshots add two keys to ``Game.to_dict()``:
``controllers`` (``{"blue": "human" | opponent key, "orange": ...}``) and
``opponents`` (the list of available computer opponents), plus ``plies`` (moves
played so far) and ``history_lengths`` (half-moves recorded at each ply).
"""

from __future__ import annotations

import argparse
import json
import math
import threading
from collections.abc import Callable
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from leverage import Game, GameConfig, IllegalMoveError, Move, Player, Square
from leverage.opponents import OPPONENTS, Opponent, create_opponent, describe_opponents
from leverage.timeline import Timeline

INDEX_HTML = Path(__file__).parent / "static" / "index.html"
HUMAN = "human"
"""Controller key for a colour played by a person in the browser."""

DEFAULT_TURN_LIMIT = 400
"""Turn limit for games played in the browser, so computer games always end."""


class BadRequestError(Exception):
    """A client error that should be reported as HTTP 400."""


class GameState:
    """Thread-safe holder for the single game served by this process.

    The game is kept as a :class:`Timeline`, so every earlier position can be
    shown again and moves can be taken back.
    """

    def __init__(self) -> None:
        """Start with a fresh game."""
        self._lock = threading.Lock()
        self._turn_limit: int | None = DEFAULT_TURN_LIMIT
        self._timeline = Timeline(Game(GameConfig(turn_limit=self._turn_limit)))
        self._controllers: dict[Player, str] = dict.fromkeys(Player, HUMAN)
        self._opponents: dict[Player, Opponent] = {}

    def snapshot(self) -> dict[str, Any]:
        """Return the current game snapshot."""
        with self._lock:
            return self._snapshot()

    @property
    def _game(self) -> Game:
        """The live position (read it; change it only through the timeline)."""
        return self._timeline.current

    def _snapshot(self, game: Game | None = None) -> dict[str, Any]:
        """Snapshot of ``game`` (default: the live one) plus controllers and
        timeline details. Caller holds the lock."""
        snapshot = (game or self._game).to_dict()
        snapshot["controllers"] = {player.value: key for player, key in self._controllers.items()}
        snapshot["opponents"] = describe_opponents()
        snapshot["plies"] = self._timeline.plies
        snapshot["history_lengths"] = self._timeline.history_lengths()
        return snapshot

    def undo(self, _payload: Any) -> dict[str, Any]:
        """Take back the last move and return the new live snapshot.

        Against a computer, its reply is taken back too, so the person
        playing gets their own move back rather than watching the computer
        immediately play again.

        Raises:
            BadRequestError: if no move has been played.
        """
        with self._lock:
            if self._timeline.plies == 0:
                raise BadRequestError("there is no move to undo")
            self._timeline.undo()
            someone_human = HUMAN in self._controllers.values()
            while (
                someone_human
                and self._timeline.plies > 0
                and self._game.current_player in self._opponents
            ):
                self._timeline.undo()
            return self._snapshot()

    def settings(self, payload: Any) -> dict[str, Any]:
        """Change settings that can apply mid-game; currently ``turn_limit``.

        The new turn limit (a positive whole number, or null for none) is used
        by the game in progress from its next move, and by later games.

        Raises:
            BadRequestError: if the turn limit is malformed.
        """
        if not isinstance(payload, dict) or "turn_limit" not in payload:
            raise BadRequestError('expected a JSON object {"turn_limit": number or null}')
        limit = payload["turn_limit"]
        with self._lock:
            try:
                config = replace(self._game.config, turn_limit=limit)
            except ValueError as exc:
                raise BadRequestError(str(exc)) from exc
            self._turn_limit = limit
            self._game.config = config
            return self._snapshot()

    def position(self, payload: Any) -> dict[str, Any]:
        """Read-only snapshot of the game after ``payload["ply"]`` moves.

        Raises:
            BadRequestError: if the ply is missing or out of range.
        """
        ply = payload.get("ply") if isinstance(payload, dict) else None
        if isinstance(ply, bool) or not isinstance(ply, int):
            raise BadRequestError('expected a JSON object {"ply": integer}')
        with self._lock:
            try:
                past = self._timeline.position(ply)
            except IndexError as exc:
                raise BadRequestError(str(exc)) from exc
            snapshot = self._snapshot(past)
            snapshot["legal_moves"] = []  # a past position is for looking at only
            return snapshot

    def continuations(self, payload: Any) -> dict[str, Any]:
        """Where a move begun along ``payload["path"]`` can go next.

        Raises:
            BadRequestError: if the payload is malformed or the path is illegal.
        """
        if not isinstance(payload, dict) or not isinstance(payload.get("path"), list):
            raise BadRequestError('expected a JSON object {"path": [[row, col], ...]}')
        try:
            squares = tuple(Square(int(row), int(col)) for row, col in payload["path"])
        except (TypeError, ValueError) as exc:
            raise BadRequestError(f"malformed path: {exc}") from exc
        if not squares:
            raise BadRequestError("the path needs at least the starting square")
        with self._lock:
            try:
                return self._game.continuations(squares).to_dict()
            except IllegalMoveError as exc:
                raise BadRequestError(str(exc)) from exc

    def computer_move(self, _payload: Any) -> dict[str, Any]:
        """Let the computer opponent controlling the current colour play one move.

        Raises:
            BadRequestError: if the game is over or a human controls this turn.
        """
        with self._lock:
            if self._game.is_over:
                raise BadRequestError("the game is over")
            opponent = self._opponents.get(self._game.current_player)
            if opponent is None:
                raise BadRequestError("it is a human player's turn")
            self._timeline.play(opponent.choose_move(self._game))
            return self._snapshot()

    def move(self, payload: Any) -> dict[str, Any]:
        """Apply a move described by ``payload`` and return the new snapshot.

        Raises:
            BadRequestError: if the payload is malformed or the move is illegal.
        """
        if not isinstance(payload, dict) or not isinstance(payload.get("path"), list):
            raise BadRequestError('expected a JSON object {"path": [[row, col], ...]}')
        try:
            move = Move.from_dict(payload)
        except (KeyError, TypeError, ValueError) as exc:
            raise BadRequestError(f"malformed move: {exc}") from exc
        with self._lock:
            if self._game.current_player in self._opponents and not self._game.is_over:
                raise BadRequestError("it is the computer's turn")
            try:
                self._timeline.play(move)
            except IllegalMoveError as exc:
                raise BadRequestError(str(exc)) from exc
            return self._snapshot()

    def reset(self, payload: Any) -> dict[str, Any]:
        """Replace the game with a fresh one and return its snapshot.

        ``payload`` may be None/empty, or an object with any of ``tolerance``
        (the board's imbalance sensitivity) and ``blue`` / ``orange`` (``"human"``
        or an opponent key; default human).

        Raises:
            BadRequestError: if the payload or tolerance is malformed.
        """
        tolerance = _tolerance(payload)
        options: dict[str, Any] = {"turn_limit": self._turn_limit}
        if tolerance is not None:
            options["tolerance"] = tolerance
        try:
            game = Game(GameConfig(**options))
        except ValueError as exc:  # e.g. tolerance below the engine's minimum
            raise BadRequestError(str(exc)) from exc
        controllers = {player: _controller(payload, player) for player in Player}
        with self._lock:
            self._timeline = Timeline(game)
            self._controllers = controllers
            self._opponents = {
                player: create_opponent(key) for player, key in controllers.items() if key != HUMAN
            }
            return self._snapshot()


def _tolerance(payload: Any) -> float | None:
    """Extract an optional finite ``tolerance`` from a /api/new body.

    Range checks (the minimum tolerance) are left to ``GameConfig``.
    """
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise BadRequestError('expected an empty body or a JSON object {"tolerance": number}')
    value = payload.get("tolerance")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BadRequestError("tolerance must be a number")
    return float(value)


def _controller(payload: Any, player: Player) -> str:
    """Read who controls ``player`` from a /api/new body (default human)."""
    value = payload.get(player.value, HUMAN) if isinstance(payload, dict) else HUMAN
    if value != HUMAN and value not in OPPONENTS:
        choices = ", ".join([HUMAN, *OPPONENTS])
        raise BadRequestError(f"{player.value} must be one of: {choices}")
    return str(value)


STATE = GameState()

# A route handler receives the parsed JSON body (None for GET) and returns a
# JSON-serialisable response object.
JsonHandler = Callable[[Any], dict[str, Any]]

API_ROUTES: dict[tuple[str, str], JsonHandler] = {
    ("GET", "/api/state"): lambda _body: STATE.snapshot(),
    ("POST", "/api/move"): STATE.move,
    ("POST", "/api/computer-move"): STATE.computer_move,
    ("POST", "/api/continuations"): STATE.continuations,
    ("POST", "/api/undo"): STATE.undo,
    ("POST", "/api/position"): STATE.position,
    ("POST", "/api/settings"): STATE.settings,
    ("POST", "/api/new"): STATE.reset,
}


class Handler(BaseHTTPRequestHandler):
    """Dispatch requests to the static page or the JSON API route table."""

    def do_GET(self) -> None:
        """Serve the index page or a GET API route."""
        if self.path in ("/", "/index.html"):
            self._send(200, INDEX_HTML.read_bytes(), "text/html; charset=utf-8")
        else:
            self._dispatch("GET", body=None)

    def do_POST(self) -> None:
        """Parse the JSON body and serve a POST API route."""
        try:
            body = self._read_json()
        except BadRequestError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        self._dispatch("POST", body)

    def _dispatch(self, method: str, body: Any) -> None:
        """Look up ``(method, path)`` in the route table and run it."""
        handler = API_ROUTES.get((method, self.path))
        if handler is None:
            self._send_json(404, {"error": f"no route for {method} {self.path}"})
            return
        try:
            self._send_json(200, handler(body))
        except BadRequestError as exc:
            self._send_json(400, {"error": str(exc)})

    def _read_json(self) -> Any:
        """Read and decode the request body; an empty body decodes to None."""
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw.strip():
            return None
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise BadRequestError(f"malformed JSON: {exc}") from exc

    def _send_json(self, status: int, obj: dict[str, Any]) -> None:
        """Send ``obj`` as a JSON response."""
        self._send(status, json.dumps(obj).encode(), "application/json")

    def _send(self, status: int, data: bytes, content_type: str) -> None:
        """Send a complete response with the given body."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def main(argv: list[str] | None = None) -> None:
    """Parse arguments and serve forever on 127.0.0.1."""
    parser = argparse.ArgumentParser(description="Play Leverage in your browser.")
    parser.add_argument("--port", type=int, default=8000, help="port (default 8000)")
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Leverage running at http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

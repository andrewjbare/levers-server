# Leverage engine — design contract

This document is the single source of truth shared by the game representation
(`leverage/` package) and the web UI (`web/`). Rules come from the 1983 Milton
Bradley rulebook (`leverage.pdf`); interpretations of ambiguous points are
marked **[assumption]**.

## Board geometry

- 9 rows (`row` 0..8, top to bottom) × 14 columns (`col` 0..13, left to right).
- Column 0 is BLUE's scoring-peg row, column 13 is ORANGE's. Pieces may never
  enter (or land in) a peg column. Playable columns are 1..12: the board is
  12 ranks long.
- The fulcrum is halfway along, between columns 6 and 7 (position 6.5). A
  square's **lever arm** is `col - 6.5`
  (negative = BLUE's side, positive = ORANGE's side).
- BLUE owns the left half and starts on the left; ORANGE owns the right half.

### Safety zones (15 squares each)

BLUE's safety zone, as `(row, col)`:

```
row 1: (1,3)
row 2: (2,2) (2,3)
row 3: (3,1) (3,2) (3,3)
row 4: (4,1) (4,2) (4,3)
row 5: (5,1) (5,2) (5,3)
row 6: (6,2) (6,3)
row 7: (7,3)
```

ORANGE's safety zone is the mirror image: `(row, 13 - col)`.

### Starting position (BLUE; ORANGE is mirrored)

- Large (3):  (3,1) (4,1) (5,1)
- Medium (5): (2,2) (3,2) (4,2) (5,2) (6,2)
- Small (7):  (1,3) (2,3) (3,3) (4,3) (5,3) (6,3) (7,3)
- Scoring pegs: 9 per player, one in every row of the player's peg column.

BLUE moves first.

## Movement

- One move per turn, moving one of your own pieces.
- **Step:** to any of the 8 adjacent squares, which must be empty and playable.
- **Jump:** over an adjacent occupied square (any piece, either colour), in any
  of 8 directions, landing on the empty playable square directly beyond.
  Jumps may be chained; direction may change between hops. Jumping is optional.
- A move is a **path** of squares: `[origin, hop1, hop2, ...]`. A step is a
  path of length 2 whose squares are adjacent. A jump chain is a path whose
  consecutive squares are exactly 2 apart in one of the 8 directions with an
  occupied square in between. Steps and jumps cannot be mixed in one move.
- A jump chain may be as long as the player likes, going back and forth over
  the same pieces (and over its own starting square) any number of times.
  A chain may stop on any square it lands on, including its own starting
  square (so a chain that only goes out and back is effectively a pass).

## Capturing

When a hop passes over an enemy piece, it is captured (removed immediately,
mid-chain) iff **all** hold:

1. the moving piece is SMALL or MEDIUM (LARGE never captures);
2. the jumped piece is MEDIUM or LARGE (SMALL is never captured);
3. the jumped piece is **not standing in either safety zone**.

Capture is mandatory when these hold. Because captured pieces vanish at once,
a piece jumped twice in one chain was never capturable, matching the rules.

## Balance and tilt

Each object has a weight (configurable, defaults below):

| object | default weight |
|--------|----------------|
| small  | 1.0 |
| medium | 1.5 |
| large  | 2.0 |
| scoring peg | 1.0 |

`torque = Σ weight × (col − 6.5)` over every piece and peg on the board.

- `|torque| <= tolerance` → board is **level**.
- `torque < −tolerance` → BLUE's side is down. `torque > tolerance` → ORANGE's.
- `tolerance` is the board's imbalance sensitivity (lower = more sensitive).
  Default = 7.0 (a fixed default, independent of peg weight).
  The minimum is half the torque of one peg (`peg_weight × 6.5 / 2` = 3.25), so
  a peg removal can never swing the board past level onto the other side.
  The tolerance is chosen when a new game starts (settings panel in the UI)
  and stays fixed for that game.

After every move (including its captures) the tilt is resolved: while the
board tilts toward a player, that player removes one scoring peg. If the board
still tilts toward a player who has **no pegs left**, that player **loses**.
It does not matter who made the move.

## Game end

Checked after tilt resolution, in this order:

1. **Tipped out:** board tilts toward a player with zero pegs → the other wins.
2. **Invasion:** if every remaining piece of the player who just moved stands
   in the opponent's safety zone, the game ends. More pegs than the opponent →
   mover wins; equal → draw; fewer → opponent wins **[assumption]**.
3. **Turn limit** (optional, `GameConfig(turn_limit=n)`, not in the rulebook):
   once the turn number passes `n` the game ends on pegs (more pegs wins,
   equal is a draw). Off by default; the web app uses 400.
4. Otherwise the turn passes. If the next player has no legal move they pass
   **[assumption]**; if neither player can move, the game ends and the player
   with more pegs wins (draw if equal).

## Square names and notation

Like chess, with BLUE as White. Seen from BLUE's end, files `a`–`i` run left
to right (file = row, `a` = row 0) and ranks `1`–`12` run away from BLUE
(rank = column). Peg columns have no names. `a1` is BLUE's near-left corner,
`i12` ORANGE's. (`leverage/geometry.py`: `square_name`, `parse_square_name`.)

A move lists the squares its piece visits: `c3 d4`, or for a jump chain
`c11 a9 xa7 c5 a3 a1`, where `x` marks the landing square of a hop that
captured. Then `B` / `O` once per scoring peg Blue / Orange removed (that side
tipped down), plus once more if that side stayed down with no pegs left, and
`#` attached to the last token if the game ended. A pass is
`--`. (`leverage/notation.py`.) The UI numbers them like a chess score sheet:
`1. <blue> <orange>`.

## Python API (`leverage` package)

```python
from leverage import Game, GameConfig, Move, Square, IllegalMoveError

game = Game()  # or Game(GameConfig(tolerance=5.0))
moves: list[Move] = game.legal_moves()
result = game.apply_move(Move(path=(Square(4, 3), Square(4, 4))))  # raises IllegalMoveError
snapshot: dict = game.to_dict()  # JSON-serialisable, schema below
move = Move.from_dict({"path": [[4, 3], [4, 4]]})
```

- `Square` is a `NamedTuple(row: int, col: int)`.
- `Move` is a frozen dataclass with `path: tuple[Square, ...]`, plus
  `to_dict()` / `from_dict()`.
- `legal_moves()` returns one representative path per distinct outcome
  (origin, destination, set of captured squares). `apply_move` validates the
  submitted path hop by hop and does not require it to be in that list.
- `continuations(path)` says where a move begun along `path` can go next:
  `PartialMove(next_squares, complete, captures)`. It follows the rules hop by
  hop, so it reaches every legal chain (including ones that pass back over
  the starting square). The UI builds moves with it; `legal_moves()` keeps one
  path per outcome and is meant for computer opponents.
- `apply_move` returns a `MoveResult` and raises `IllegalMoveError` for any
  illegal move, including moves made after the game is over.

### `Game.to_dict()` schema

```jsonc
{
  "rows": 9, "cols": 14, "fulcrum_col": 6.5,
  "peg_cols": {"blue": 0, "orange": 14},
  "safety_zones": {"blue": [[r, c], ...], "orange": [[r, c], ...]},
  "weights": {"small": 1.0, "medium": 1.5, "large": 2.0, "peg": 1.0},
  "tolerance": 7.0,
  "turn_limit": null,                  // or a number of turns (see Game end)
  "min_tolerance": 3.25,
  "pieces": [{"id": 0, "player": "blue", "size": "large", "row": 3, "col": 1}, ...],
  "pegs": {"blue": 9, "orange": 9},
  "captured": {"blue": ["medium", ...], "orange": []},  // sizes of each colour's captured pieces
  "pegs_lost": {"blue": 0, "orange": 0},              // scoring pegs removed so far
  "history": [{"player": "blue", "notation": "e3 e4", "torque_before_pegs": 1.0}, ...],
                                      // every half-move (see Notation); torque_before_pegs is
                                      // the torque right after it, before pegs came off (null for a pass)
  "last_move": {"path": [[r, c], ...], "captures": [[r, c], ...]},  // null before the first move
  "torque": 0.0,                       // after tilt resolution
  "tilt": "level",                     // "level" | "blue" | "orange" = side that is down
  "current_player": "blue",
  "turn_number": 1,
  "game_over": false,
  "winner": null,                      // null | "blue" | "orange" | "draw"
  "end_reason": null,                  // human-readable string or null
  "last_events": ["Blue moved small (4,3) → (4,4)", ...],
  "legal_moves": [{"path": [[r, c], ...], "captures": [[r, c], ...]}, ...]
}
```

## Computer opponents (`leverage/opponents/`)

Each algorithm is one module with one `Opponent` subclass (`base.py`):
class attributes `key`, `name`, `description`, and
`choose_move(game) -> Move`, which returns one of the current player's legal
moves without changing the game. Randomness comes from `self.rng`, seeded via
the constructor, so seeded opponents are repeatable. `registry.py` lists the
classes; `create_opponent(key, seed)` builds one.

| key | module | how it chooses |
|-----|--------|----------------|
| `deep_search` | `deep_search.py` | Alpha-beta minimax with iterative deepening, about 1 s per move (usually 3 moves deep); same scoring as `lookahead`, cheap leaves via incremental torque, quicker wins preferred |
| `lookahead` | `lookahead.py` | Two-ply minimax: each move is worth its worst opponent reply; positions score 10 per peg ahead plus torque toward the opponent, ±1,000,000 for a win/loss |
| `max_torque` | `max_torque.py` | Move (with captures) leaving the most torque toward the opponent, before pegs are removed |
| `advancer` | `advancer.py` | Move carrying a piece the most columns forward; ties → heaviest piece |
| `random` | `random_mover.py` | Uniformly random legal move |

Only `lookahead` and `deep_search` look beyond their own move. Ties are broken at random.

`leverage/match.py` plays two opponents headlessly; a game reaching the turn
limit (default 400) is decided on pegs. `python -m leverage.tournament`
runs a round robin, swapping colours every game.

## Web layer (`web/`)

Standard library only (`http.server`), one game in memory.

| method | path | body | response |
|--------|------|------|----------|
| GET  | `/` | — | `web/static/index.html` |
| GET  | `/api/state` | — | snapshot |
| POST | `/api/move` | `{"path": [[r, c], ...]}` | snapshot, or 400 `{"error": "..."}` |
| POST | `/api/continuations` | `{"path": [[r, c], ...]}` | `{"next": [[r, c], ...], "complete": bool, "captures": [[r, c], ...]}`, or 400 if the path is illegal |
| POST | `/api/undo` | — | live snapshot after taking back the last move; against a computer, its reply is taken back too so a human is to move; 400 if nothing to undo |
| POST | `/api/settings` | `{"turn_limit": n or null}` | live snapshot; the turn limit applies to the game in progress from its next move and to later games (web default 400); 400 if not a positive whole number |
| POST | `/api/position` | `{"ply": n}` | read-only snapshot after `n` moves (`legal_moves` empty), for replay; 400 if out of range |
| POST | `/api/computer-move` | — | snapshot after the computer controlling the current colour moves; 400 if a human is to move or the game is over |
| POST | `/api/new` | optional `{"tolerance": float, "blue": ctrl, "orange": ctrl}` | snapshot of a fresh game (400 if tolerance < 3.25 or not a number); omitted → default |

`ctrl` is `"human"` (default) or an opponent key. `/api/move` returns 400
while a computer controls the side to move. Web snapshots add `"plies"` (moves played) and `"history_lengths"`
(half-moves recorded at each ply), and
`"controllers": {"blue": ctrl, "orange": ctrl}` and
`"opponents": [{"key", "name", "description"}, ...]` to `Game.to_dict()`.

Run with `python -m web.server` from the repository root (default port 8000).

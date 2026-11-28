# Leverage

A Python engine and browser UI for *Leverage* (Milton Bradley, 1983), a
two-player strategy game played on a seesaw board.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m web.server          # http://127.0.0.1:8000
```

Press **New game** in the top bar to choose **Human** or a computer opponent
for each colour (and the board's tolerance), then **Start game**.
Computer-vs-computer games play themselves; the gear menu has the computer
delay and a pause switch for watching.

Pit computer opponents against each other from the command line:

```bash
.venv/bin/python -m leverage.tournament                    # round robin, all opponents
.venv/bin/python -m leverage.tournament max_torque random --games 50
```

## Check

```bash
.venv/bin/pytest && .venv/bin/mypy --strict leverage tests web && .venv/bin/ruff check .
```

## Layout

| Path | Responsibility |
|------|----------------|
| `docs/DESIGN.md` | Rules as implemented, interpretations, API and JSON contract |
| `leverage/pieces.py` | Players, piece sizes, who can capture whom |
| `leverage/geometry.py` | Squares, board shape, safety zones, starting layout |
| `leverage/config.py` | Weights and imbalance tolerance |
| `leverage/board.py` | Piece positions and scoring-peg counts |
| `leverage/moves.py` | Move validation, captures, legal-move generation |
| `leverage/balance.py` | Torque, tilt, peg-removal penalties |
| `leverage/game.py` | Turn flow, win conditions, JSON snapshot |
| `leverage/opponents/` | Computer opponents, one algorithm per file, plus `registry.py` |
| `leverage/timeline.py` | Every position of a game, for undo and replay |
| `leverage/match.py`, `leverage/tournament.py` | Headless games and round-robin CLI |
| `web/server.py` | Standard-library HTTP server and JSON API |
| `web/static/index.html` | SVG board and click-to-move UI |
| `tests/` | pytest suite |

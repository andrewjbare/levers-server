# Levers

A Python engine and browser UI for *Levers*, a two-player strategy game played
on a seesaw board. Its rules are adapted from a 1983 board game's rulebook
(`levers.pdf`).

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
.venv/bin/python -m levers.tournament                    # round robin, all opponents
.venv/bin/python -m levers.tournament max_torque random --games 50
```

## Check

```bash
.venv/bin/pytest && .venv/bin/mypy --strict levers tests web && .venv/bin/ruff check .
```

## Layout

| Path | Responsibility |
|------|----------------|
| `docs/DESIGN.md` | Rules as implemented, interpretations, API and JSON contract |
| `levers/pieces.py` | Players, piece sizes, who can capture whom |
| `levers/geometry.py` | Squares, board shape, safety zones, starting layout |
| `levers/config.py` | Weights and imbalance tolerance |
| `levers/board.py` | Piece positions and scoring-peg counts |
| `levers/moves.py` | Move validation, captures, legal-move generation |
| `levers/balance.py` | Torque, tilt, peg-removal penalties |
| `levers/game.py` | Turn flow, win conditions, JSON snapshot |
| `levers/opponents/` | Computer opponents, one algorithm per file, plus `registry.py` |
| `levers/timeline.py` | Every position of a game, for undo and replay |
| `levers/match.py`, `levers/tournament.py` | Headless games and round-robin CLI |
| `web/server.py` | Standard-library HTTP server and JSON API |
| `web/static/index.html` | SVG board and click-to-move UI |
| `tests/` | pytest suite |

"""Command-line round robin between computer opponents.

Examples (from the repository root)::

    python -m leverage.tournament                       # every opponent vs every other
    python -m leverage.tournament max_torque random     # just these two
    python -m leverage.tournament max_torque advancer --games 50 --tolerance 10

Each pair plays ``--games`` games, swapping colours every game so neither
opponent always moves first.
"""

from __future__ import annotations

import argparse
import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from leverage.config import DEFAULT_TOLERANCE, GameConfig
from leverage.match import DEFAULT_TURN_LIMIT, play_match
from leverage.opponents import OPPONENTS, create_opponent
from leverage.pieces import Player

DRAW = "draw"


@dataclass
class PairingRecord:
    """Wins, draws and losses between two opponents (from ``first``'s view)."""

    first: str
    second: str
    tally: Counter[str] = field(default_factory=Counter)
    reasons: Counter[str] = field(default_factory=Counter)
    turns: list[int] = field(default_factory=list)

    def summary(self) -> str:
        """One line: ``first W-D-L second (avg turns)``."""
        wins, draws, losses = (self.tally[k] for k in (self.first, DRAW, self.second))
        average = sum(self.turns) / len(self.turns) if self.turns else 0
        return (
            f"{self.first:>12} {wins:3d} W {draws:3d} D {losses:3d} L  vs {self.second:<12}"
            f" avg {average:5.1f} turns"
        )


def play_pairing(
    first: str, second: str, games: int, config: GameConfig, turn_limit: int, seed: int
) -> PairingRecord:
    """Play ``games`` games between two opponents, alternating colours."""
    record = PairingRecord(first, second)
    for index in range(games):
        blue_key, orange_key = (first, second) if index % 2 == 0 else (second, first)
        blue = create_opponent(blue_key, seed=seed + 2 * index)
        orange = create_opponent(orange_key, seed=seed + 2 * index + 1)
        result = play_match(blue, orange, config, turn_limit)
        keys = {Player.BLUE: blue_key, Player.ORANGE: orange_key}
        record.tally[DRAW if result.winner is None else keys[result.winner]] += 1
        record.reasons[_short_reason(result.reason)] += 1
        record.turns.append(result.turns)
    return record


def _short_reason(reason: str) -> str:
    """Group end reasons into a few buckets for the report."""
    for marker, label in (("tipped out", "tipped out"), ("turn limit", "turn limit")):
        if marker in reason:
            return label
    return "invasion/other"


def main(argv: Sequence[str] | None = None) -> None:
    """Parse arguments, run the round robin, and print one line per pairing."""
    parser = argparse.ArgumentParser(description="Play computer opponents against each other.")
    parser.add_argument(
        "opponents", nargs="*", help=f"any of: {', '.join(OPPONENTS)} (default: all)"
    )
    parser.add_argument("--games", type=int, default=20, help="games per pairing (default 20)")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)
    parser.add_argument("--turn-limit", type=int, default=DEFAULT_TURN_LIMIT)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    keys: list[str] = args.opponents or list(OPPONENTS)
    unknown = [key for key in keys if key not in OPPONENTS]
    if unknown:
        parser.error(f"unknown opponent(s): {', '.join(unknown)}")
    config = GameConfig(tolerance=args.tolerance)
    pairings = itertools.combinations(keys, 2) if len(keys) > 1 else [(keys[0], keys[0])]
    for first, second in pairings:
        record = play_pairing(first, second, args.games, config, args.turn_limit, args.seed)
        endings = ", ".join(f"{count} {reason}" for reason, count in record.reasons.items())
        print(f"{record.summary()}  ({endings})")


if __name__ == "__main__":
    main()

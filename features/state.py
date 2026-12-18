"""IN MEMORY player history for pipeline"""

from __future__ import annotations
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date
from typing import Any

@dataclass
class MatchRecord:
    match_id: int
    played_on: date
    surface: str
    opponent_id: int
    won: bool
    elo_before: float
    opponent_elo_before: float
    surface_elo_before: float
    opponent_surface_elo_before: float
    aces: float | None = None
    serve_points: float | None = None
    first_serve_in: float | None = None
    first_serve_won: float | None = None
    second_serve_won: float | None = None
    bp_saved: float | None = None
    bp_faced: float | None = None

@dataclass
class PlayerState:
    elo_overall: float = 1500.0
    elo_hard: float = 1500.0
    elo_clay: float = 1500.0
    elo_grass: float = 1500.0
    elo_carpet: float = 1500.0
    rating_deviation: float = 350.0
    matches_played: int = 0
    wins: int = 0
    losses: int = 0
    last_match_date: date | None = None
    last_surface_match_date: dict[str, date] = field(default_factory=dict)
    last_known_rank: int | None = None
    last_known_rank_points: int | None = None
    recent_results: deque = field(default_factory=lambda: deque(maxlen=500))
    recent_aces: deque = field(default_factory=lambda: deque(maxlen=500))
    recent_matches: deque = field(default_factory=lambda: deque(maxlen=500))
    surface_matches: dict[str, deque] = field(
        default_factory=lambda: defaultdict(lambda: deque(maxlen=500))
    )
    h2h: dict[int, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))
    streak: int = 0

    def surface_elo(self, surface: str) -> float:
        return float(getattr(self, f"elo_{normalise_surface(surface)}", self.elo_overall))

    def add_record(self, record: MatchRecord) -> None:
        self.recent_matches.append(record)
        self.recent_results.append(int(record.won))
        if record.aces is not None:
            self.recent_aces.append(float(record.aces))
        self.surface_matches[record.surface].append(record)
        self.h2h[record.opponent_id][0 if record.won else 1] += 1
        self.matches_played += 1
        if record.won:
            self.wins += 1
            self.streak = self.streak + 1 if self.streak >= 0 else 1
        else:
            self.losses += 1
            self.streak = self.streak - 1 if self.streak <= 0 else -1
        self.last_match_date = record.played_on
        self.last_surface_match_date[record.surface] = record.played_on

def normalise_surface(surface: str | None) -> str:
    value = (surface or "").strip().lower()
    return value if value in {"hard", "clay", "grass", "carpet"} else "hard"


def init_player_state() -> PlayerState:
    return PlayerState()

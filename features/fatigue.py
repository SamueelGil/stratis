"""REST, SCHEDULE DENSITY AND SURFACE_SECIFIC ACTIVITY"""

from __future__ import annotations
from datetime import timedelta


def days_since_last_match(state, current_date) -> int | None:
    if state.last_match_date is None:
        return None
    return max(0, (current_date - state.last_match_date). days)

def days_since_last_surface_match(state, surface: str, current_date, default: int = 60) -> int:
    last = state.last_surface_match_date.get(surface)
    return max(0, (current_date - last).days) if last else default

def games_played_last_days(state, current_date, days: int) -> int:
    cutoff = current_date - timedelta(days=days)
    return sum(r.played_on >= cutoff for r in state.recent_matches)

def back_to_back_flag(state, current_date, threshold_days: int = 2) -> int:
    days = days_since_last_match(state, current_date)
    return int(days is not None and days < threshold_days)


def surface_volume_last_days(state, current_date, surface: str,
                             days: int = 365) -> int:
    cutoff = current_date - timedelta(days=days)
    return sum(r.played_on >= cutoff for r in state.surface_matches.get(surface, ()))


def surface_win_rate_last_days(state, current_date, surface: str,
                               days: int = 365) -> float:
    cutoff = current_date - timedelta(days=days)
    records = [r for r in state.surface_matches.get(surface, ()) if r.played_on >= cutoff]
    return sum(r.won for r in records) / len(records) if records else 0.0
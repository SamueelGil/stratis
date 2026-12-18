"""Rating trends, momentum, uncertainty and surface blending"""
from __future__ import annotations
from datetime import timedelta


def elo_trend_30d(state, current_date) -> float:
    cutoff = current_date - timedelta(days=30)
    records = [r for r in state.recent_matches if r.played_on >= cutoff]
    return state.elo_overall - records[0].elo_before if records else 0.0


def elo_trend_last_n(state, n: int = 10) -> float:
    records = list(state.recent_matches)[-n:]
    return records[-1].elo_before - records[0].elo_before if len(records) >= 2 else 0.0


def elo_momentum_last_n(state, n: int = 5) -> float:
    records = list(state.recent_matches)[-(n + 1):]
    if len(records) < n + 1:
        return 0.0
    ratings = [r.elo_before for r in records]
    return sum(b - a for a, b in zip(ratings, ratings[1:])) / n


def elo_uncertainty_proxy(state, current_date, window_days: int = 365) -> float:
    cutoff = current_date - timedelta(days=window_days)
    count = sum(r.played_on >= cutoff for r in state.recent_matches)
    return 1.0 / (count ** 0.5) if count else 1.0


def elo_surface_blended(state, surface: str) -> float:
    records = state.surface_matches.get(surface, ())
    weight = min(1.0, len(records) / 20.0)
    return weight * state.surface_elo(surface) + (1.0 - weight) * state.elo_overall


def elo_decay_weighted(state, current_date, half_life_days: float = 180.0) -> float:
    records = list(state.recent_matches)
    if not records:
        return state.elo_overall
    weighted, total = 0.0, 0.0
    for record in records:
        age = max(0, (current_date - record.played_on).days)
        weight = 0.5 ** (age / half_life_days)
        weighted += record.elo_before * weight
        total += weight
    return weighted / total if total else state.elo_overall


def surface_elo_trend_last_days(state, current_date, surface: str,
                                days: int = 365) -> float:
    cutoff = current_date - timedelta(days=days)
    records = [r for r in state.surface_matches.get(surface, ()) if r.played_on >= cutoff]
    return state.surface_elo(surface) - records[0].surface_elo_before if records else 0.0

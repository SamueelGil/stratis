"""Ranking and opponent-strength features."""
from __future__ import annotations


def rank_value(value):
    return float(value) if value is not None else None


def rank_diff(rank_a, rank_b) -> float:
    return float(rank_a - rank_b) if rank_a is not None and rank_b is not None else 0.0


def rank_points_diff(points_a, points_b) -> float:
    return float(points_a - points_b) if points_a is not None and points_b is not None else 0.0


def win_rate_vs_elo_threshold(state, current_date, threshold: float = 2000.0,
                              window_days: int = 365) -> float:
    from datetime import timedelta
    cutoff = current_date - timedelta(days=window_days)
    relevant = [r for r in state.recent_matches
                if r.played_on >= cutoff and r.opponent_elo_before >= threshold]
    return (sum(r.won for r in relevant) / len(relevant)) if relevant else 0.5


def average_opponent_elo(state, n: int = 10) -> float:
    records = list(state.recent_matches)[-n:]
    return sum(r.opponent_elo_before for r in records) / len(records) if records else 1500.0


def opponent_quality_weighted_win_rate(state, n: int = 10) -> float:
    records = list(state.recent_matches)[-n:]
    total = sum(max(0.0, r.opponent_elo_before) for r in records)
    wins = sum(max(0.0, r.opponent_elo_before) for r in records if r.won)
    return wins / total if total else 0.5

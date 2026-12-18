"""Build a symmetric, deterministic pre-match feature row."""
from __future__ import annotations

from .encodings import encode_round, encode_surface, encode_surface_round, encode_tourney_level
from .fatigue import (
    back_to_back_flag, days_since_last_match, days_since_last_surface_match,
    games_played_last_days, surface_volume_last_days, surface_win_rate_last_days,
)
from .head_to_head import h2h_record, h2h_surface_win_rate
from .rankings import (
    average_opponent_elo, opponent_quality_weighted_win_rate,
    win_rate_vs_elo_threshold,
)
from .rolling_stats import rolling_avg, win_rate
from .trends import (
    elo_decay_weighted, elo_momentum_last_n, elo_surface_blended,
    elo_trend_30d, elo_trend_last_n, elo_uncertainty_proxy,
    surface_elo_trend_last_days,
)


def _diff(a, b):
    return (a or 0) - (b or 0)


def _player_features(state, opponent_id, current_date, surface, stats):
    h2h_wins, h2h_losses = h2h_record(state, opponent_id)
    serve_pct = (
        stats["first_serve_in"] / stats["serve_points"]
        if stats.get("first_serve_in") is not None
        and stats.get("serve_points") not in (None, 0) else None
    )
    return {
        "elo_overall": state.elo_overall,
        "elo_surface": state.surface_elo(surface),
        "elo_rd": state.rating_deviation,
        "win_rate_last5": win_rate(state, 5),
        "win_rate_last10": win_rate(state, 10),
        "win_rate_last20": win_rate(state, 20),
        "avg_aces_last10": rolling_avg(state.recent_aces, 10),
        "rank": stats.get("rank_at_match"),
        "rank_points": stats.get("rank_points_at_match"),
        "age": stats.get("age_at_match"),
        "h2h_wins": h2h_wins,
        "h2h_losses": h2h_losses,
        "h2h_win_rate": h2h_wins / (h2h_wins + h2h_losses) if h2h_wins + h2h_losses else 0.0,
        "h2h_surface_win_rate": h2h_surface_win_rate(state, opponent_id, surface),
        "elo_trend_30d": elo_trend_30d(state, current_date),
        "elo_trend_last10": elo_trend_last_n(state, 10),
        "days_since_last_match": days_since_last_match(state, current_date),
        "avg_opponent_elo_last10": average_opponent_elo(state, 10),
        "elo_momentum_last5": elo_momentum_last_n(state, 5),
        "elo_uncertainty": elo_uncertainty_proxy(state, current_date),
        "elo_surface_blended": elo_surface_blended(state, surface),
        "win_rate_vs_top_elo": win_rate_vs_elo_threshold(state, current_date),
        "elo_decay_weighted": elo_decay_weighted(state, current_date),
        "streak": state.streak,
        "opponent_quality_avg10": average_opponent_elo(state, 10),
        "opponent_quality_weighted_win_rate10": opponent_quality_weighted_win_rate(state, 10),
        "games_played_30d": games_played_last_days(state, current_date, 30),
        "games_played_90d": games_played_last_days(state, current_date, 90),
        "surface_win_rate_12m": surface_win_rate_last_days(state, current_date, surface),
        "surface_volume_12m": surface_volume_last_days(state, current_date, surface),
        "surface_elo_trend_12m": surface_elo_trend_last_days(state, current_date, surface),
        "days_since_last_surface_match": days_since_last_surface_match(state, surface, current_date),
        "back_to_back": back_to_back_flag(state, current_date),
        "first_serve_pct_last_match": serve_pct,
    }


def build_match_features(state_a, state_b, player_a_id: int, player_b_id: int,
                         current_date, surface: str, round_name: str,
                         tourney_level: str, best_of, stats_a: dict, stats_b: dict) -> dict:
    """All state-derived values are pre-match; current-match stats are not features."""
    a = _player_features(state_a, player_b_id, current_date, surface, stats_a)
    b = _player_features(state_b, player_a_id, current_date, surface, stats_b)

    row = {
        "player_a_id": player_a_id,
        "player_b_id": player_b_id,
        "surface": surface,
        "best_of": best_of,
        "tourney_level": tourney_level,
        "surface_encoded": encode_surface(surface),
        "round_encoded": encode_round(round_name),
        "surface_round_encoded": encode_surface_round(surface, round_name),
        "tourney_level_encoded": encode_tourney_level(tourney_level),
    }
    for key, value in a.items():
        row[f"{key}_a"] = value
    for key, value in b.items():
        row[f"{key}_b"] = value

    diff_keys = [
        "elo_overall", "elo_surface", "elo_rd", "win_rate_last5",
        "win_rate_last10", "win_rate_last20", "avg_aces_last10", "rank",
        "rank_points", "age", "h2h_win_rate", "h2h_surface_win_rate",
        "elo_trend_30d", "elo_trend_last10", "days_since_last_match",
        "avg_opponent_elo_last10", "elo_momentum_last5", "elo_uncertainty",
        "elo_surface_blended", "win_rate_vs_top_elo", "elo_decay_weighted",
        "streak", "opponent_quality_avg10",
        "opponent_quality_weighted_win_rate10", "games_played_30d",
        "games_played_90d", "surface_win_rate_12m", "surface_volume_12m",
        "surface_elo_trend_12m", "days_since_last_surface_match", "back_to_back",
    ]
    for key in diff_keys:
        av, bv = a.get(key), b.get(key)
        row[f"{key}_diff"] = (
            float(av) - float(bv) if av is not None and bv is not None else 0.0
        )
    row["h2h_wins_a"] = a["h2h_wins"]
    row["h2h_wins_b"] = b["h2h_wins"]
    return row

"""Add model feature columns absent from the original v3 schema."""
from __future__ import annotations

FEATURE_COLUMNS = {
    "surface_encoded": "INTEGER",
    "round_encoded": "INTEGER",
    "surface_round_encoded": "INTEGER",
    "tourney_level_encoded": "INTEGER",
    "elo_overall_diff": "REAL",
    "elo_surface_diff": "REAL",
    "elo_rd_diff": "REAL",
    "win_rate_last5_diff": "REAL",
    "win_rate_last10_diff": "REAL",
    "win_rate_last20_diff": "REAL",
    "avg_aces_last10_diff": "REAL",
    "rank_diff": "REAL",
    "rank_points_diff": "REAL",
    "age_diff": "REAL",
    "h2h_win_rate_diff": "REAL",
    "h2h_surface_win_rate_diff": "REAL",
    "elo_trend_30d_diff": "REAL",
    "elo_trend_last10_diff": "REAL",
    "days_since_last_match_diff": "REAL",
    "avg_opponent_elo_last10_diff": "REAL",
    "elo_momentum_last5_diff": "REAL",
    "elo_uncertainty_diff": "REAL",
    "elo_surface_blended_diff": "REAL",
    "win_rate_vs_top_elo_diff": "REAL",
    "elo_decay_weighted_diff": "REAL",
    "streak_diff": "REAL",
    "opponent_quality_avg10_diff": "REAL",
    "opponent_quality_weighted_win_rate10_diff": "REAL",
    "games_played_30d_diff": "REAL",
    "games_played_90d_diff": "REAL",
    "surface_win_rate_12m_diff": "REAL",
    "surface_volume_12m_diff": "REAL",
    "surface_elo_trend_12m_diff": "REAL",
    "days_since_last_surface_match_diff": "REAL",
    "back_to_back_diff": "REAL",
}


def ensure_feature_columns(conn) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(training_examples)")}
    for name, sql_type in FEATURE_COLUMNS.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE training_examples ADD COLUMN {name} {sql_type}")

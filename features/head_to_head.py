"""Incremental head-to-head calculations."""
from __future__ import annotations


def h2h_record(state, opponent_id: int) -> tuple[int, int]:
    wins, losses = state.h2h.get(opponent_id, (0, 0))
    return int(wins), int(losses)


def h2h_win_rate(state, opponent_id: int) -> float:
    wins, losses = h2h_record(state, opponent_id)
    total = wins + losses
    return wins / total if total else 0.0


def h2h_surface_win_rate(state, opponent_id: int, surface: str) -> float:
    records = [
        r for r in state.surface_matches.get(surface, ())
        if r.opponent_id == opponent_id
    ]
    return sum(r.won for r in records) / len(records) if records else 0.0


def query_h2h(conn, player_a_id: int, player_b_id: int, as_of_date: str):
    """Legacy SQL helper. Prefer PlayerState.h2h in the one-pass pipeline."""
    row = conn.execute(
        """
        SELECT
          SUM(CASE WHEN winner_id = ? THEN 1 ELSE 0 END) AS wins_a,
          SUM(CASE WHEN winner_id = ? THEN 1 ELSE 0 END) AS wins_b
        FROM matches m
        JOIN tournaments t ON t.tourney_id = m.tourney_id
        WHERE ((winner_id = ? AND loser_id = ?) OR (winner_id = ? AND loser_id = ?))
          AND t.tourney_date < ? AND m.status IN ('completed', 'retired')
        """,
        (player_a_id, player_b_id, player_a_id, player_b_id,
         player_b_id, player_a_id, as_of_date),
    ).fetchone()
    return int(row["wins_a"] or 0), int(row["wins_b"] or 0)

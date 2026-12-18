"""One chronological pass: pre-match examples, post-match snapshots."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from tqdm import tqdm

from .elo import apply_inactivity_decay, compute_k_factor, update_elo
from .feature_builder import build_match_features
from .migrations import ensure_feature_columns
from .state import MatchRecord, PlayerState, init_player_state, normalise_surface

PIPELINE_VERSION = "v1"

CHRONOLOGICAL_MATCHES_QUERY = """
SELECT
    m.*,
    t.tourney_date,
    t.surface,
    t.tourney_level,
    t.tourney_name,
    ro.round_order
FROM matches AS m
JOIN tournaments AS t ON t.tourney_id = m.tourney_id
JOIN round_order_map AS ro ON ro.round = m.round
ORDER BY t.tourney_date, ro.round_order, m.match_num, m.match_id
"""


def _as_date(value) -> date:
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def _stats_for_match(conn, match_id: int) -> dict[int, dict]:
    rows = conn.execute(
        "SELECT * FROM match_stats WHERE match_id = ?", (match_id,)
    ).fetchall()
    return {int(row["player_id"]): dict(row) for row in rows}


def _safe_num(value):
    return float(value) if value is not None else None


def _insert_training_example(
    conn, match_id: int, features: dict, label: int, sample_weight: float
) -> None:
    payload = {
        "match_id": match_id,
        "pipeline_version": PIPELINE_VERSION,
        **features,
        "label_a_wins": label,
        "sample_weight": sample_weight,
    }
    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(training_examples)")
    ]
    payload = {key: value for key, value in payload.items() if key in columns}
    names = list(payload)
    sql = (
        f"INSERT OR REPLACE INTO training_examples ({','.join(names)}) "
        f"VALUES ({','.join('?' for _ in names)})"
    )
    conn.execute(sql, tuple(payload[name] for name in names))


def _insert_snapshot(
    conn, player_id: int, state: PlayerState, match,
    match_date: date, rank, rank_points, surface: str
) -> None:
    surface_records = list(state.surface_matches.get(surface, ()))
    last10 = list(state.recent_matches)[-10:]
    last10_surface = [r for r in surface_records][-10:]
    aces = [r.aces for r in last10 if r.aces is not None]
    first_serve_rates = [
        r.first_serve_in / r.serve_points
        for r in last10
        if r.first_serve_in is not None and r.serve_points not in (None, 0)
    ]

    payload = {
        "pipeline_version": PIPELINE_VERSION,
        "player_id": player_id,
        "as_of_date": match["tourney_date"],
        "as_of_round_order": match["round_order"],
        "as_of_match_num": match["match_num"],
        "triggering_match_id": match["match_id"],
        "elo_overall": state.elo_overall,
        "elo_hard": state.elo_hard,
        "elo_clay": state.elo_clay,
        "elo_grass": state.elo_grass,
        "elo_rating_deviation": state.rating_deviation,
        "matches_last_10": len(last10),
        "win_rate_last_10": (
            sum(r.won for r in last10) / len(last10) if last10 else 0.0
        ),
        "win_rate_last_10_surface": (
            sum(r.won for r in last10_surface) / len(last10_surface)
            if last10_surface else 0.0
        ),
        "avg_aces_last_10": sum(aces) / len(aces) if aces else None,
        "avg_aces_last10": sum(aces) / len(aces) if aces else None,
        "avg_first_serve_pct_last10": (
            sum(first_serve_rates) / len(first_serve_rates)
            if first_serve_rates else None
        ),
        "matches_last_14_days": sum(
            (match_date - r.played_on).days <= 14
            for r in state.recent_matches
        ),
        "days_since_last_match": 0,
        "last_known_rank": rank,
        "last_known_rank_points": rank_points,
    }

    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(player_snapshots)")
    ]
    payload = {key: value for key, value in payload.items() if key in columns}
    names = list(payload)

    conn.execute(
        f"INSERT INTO player_snapshots ({','.join(names)}) "
        f"VALUES ({','.join('?' for _ in names)})",
        tuple(payload[name] for name in names),
    )


def main() -> None:
    # Import supports both the current repository layout (db/)
    # and the package layout used by some local STRATIS working copies.
    try:
        from db.connection import get_connection
    except ImportError:
        from db.connection import get_connection

    conn = get_connection()
    states: dict[int, PlayerState] = {}

    try:
        matches = conn.execute(CHRONOLOGICAL_MATCHES_QUERY).fetchall()

        # The repository connection uses SQLite autocommit. Start an explicit
        # transaction so the version rebuild and feature migration are atomic.
        conn.execute("BEGIN IMMEDIATE")
        ensure_feature_columns(conn)

        print(f"{len(matches)} matches to process.", flush=True)

        # Rebuild is deterministic and replaces all rows for this version.
        conn.execute(
            "DELETE FROM training_examples WHERE pipeline_version = ?",
            (PIPELINE_VERSION,),
        )
        conn.execute(
            "DELETE FROM player_snapshots WHERE pipeline_version = ?",
            (PIPELINE_VERSION,),
        )

        for match in tqdm(
            matches,
            total=len(matches),
            desc="Processing matches",
            unit="match",
            dynamic_ncols=True,
        ):
            status = match["status"]

            if status in ("walkover", "disqualified"):
                continue

            match_date = _as_date(match["tourney_date"])
            surface = normalise_surface(match["surface"])
            winner_id = int(match["winner_id"])
            loser_id = int(match["loser_id"])

            stats = _stats_for_match(conn, int(match["match_id"]))

            if winner_id not in stats or loser_id not in stats:
                # A match without both participant-stat rows cannot produce a
                # complete feature vector or reliable ranking snapshot.
                continue

            winner = states.setdefault(winner_id, init_player_state())
            loser = states.setdefault(loser_id, init_player_state())

            apply_inactivity_decay(winner, match_date)
            apply_inactivity_decay(loser, match_date)

            # Stable canonical player ordering: IDs, never random winner-first.
            player_a_id, player_b_id = sorted((winner_id, loser_id))

            state_a = states.setdefault(player_a_id, init_player_state())
            state_b = states.setdefault(player_b_id, init_player_state())

            stats_a = stats[player_a_id]
            stats_b = stats[player_b_id]

            features = build_match_features(
                state_a,
                state_b,
                player_a_id,
                player_b_id,
                match_date,
                surface,
                match["round"],
                match["tourney_level"],
                match["best_of"],
                stats_a,
                stats_b,
            )

            label = int(winner_id == player_a_id)
            sample_weight = 0.5 if status == "retired" else 1.0

            _insert_training_example(
                conn,
                int(match["match_id"]),
                features,
                label,
                sample_weight,
            )

            # Capture pre-match values for each participant, then update ratings.
            old_w_elo = winner.elo_overall
            old_l_elo = loser.elo_overall
            old_w_surface = winner.surface_elo(surface)
            old_l_surface = loser.surface_elo(surface)

            k_w = compute_k_factor(winner.matches_played, match["tourney_level"])
            k_l = compute_k_factor(loser.matches_played, match["tourney_level"])

            update_elo(winner, loser, surface, k_w, k_l)

            for (
                pid,
                own_state,
                opponent_state,
                own_stats,
                won,
                old_elo,
                old_surface,
                opp_elo,
                opp_surface,
            ) in (
                (
                    winner_id, winner, loser, stats[winner_id], True,
                    old_w_elo, old_w_surface, old_l_elo, old_l_surface,
                ),
                (
                    loser_id, loser, winner, stats[loser_id], False,
                    old_l_elo, old_l_surface, old_w_elo, old_w_surface,
                ),
            ):
                record = MatchRecord(
                    match_id=int(match["match_id"]),
                    played_on=match_date,
                    surface=surface,
                    opponent_id=loser_id if pid == winner_id else winner_id,
                    won=won,
                    elo_before=old_elo,
                    opponent_elo_before=opp_elo,
                    surface_elo_before=old_surface,
                    opponent_surface_elo_before=opp_surface,
                    aces=_safe_num(own_stats.get("aces")),
                    serve_points=_safe_num(own_stats.get("serve_points")),
                    first_serve_in=_safe_num(own_stats.get("first_serve_in")),
                    first_serve_won=_safe_num(own_stats.get("first_serve_won")),
                    second_serve_won=_safe_num(own_stats.get("second_serve_won")),
                    bp_saved=_safe_num(own_stats.get("bp_saved")),
                    bp_faced=_safe_num(own_stats.get("bp_faced")),
                )

                own_state.add_record(record)
                own_state.last_known_rank = own_stats.get("rank_at_match")
                own_state.last_known_rank_points = own_stats.get(
                    "rank_points_at_match"
                )

            _insert_snapshot(
                conn,
                winner_id,
                winner,
                match,
                match_date,
                stats[winner_id].get("rank_at_match"),
                stats[winner_id].get("rank_points_at_match"),
                surface,
            )

            _insert_snapshot(
                conn,
                loser_id,
                loser,
                match,
                match_date,
                stats[loser_id].get("rank_at_match"),
                stats[loser_id].get("rank_points_at_match"),
                surface,
            )

        conn.commit()
        print(f"Pipeline complete. pipeline_version={PIPELINE_VERSION}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    main()
"""ELO RATING CALCULATIOnS"""

from __future__ import annotations

from datetime import date
from math import exp
from .state import PlayerState, normalise_surface

def compute_k_factor(matches_played: int, tourney_level: str | None) -> float:
    level = (tourney_level or "").upper()
    base = {"G": 40.0, "M": 32.0, "A": 28.0, "B": 24.0, "C": 20.0, "S": 16.0}.get(level, 24.0)
    if matches_played < 10:
        return base * 1.25
    if matches_played >= 100:
        return base * 0.75
    return base

def expected_score(elo_a: float, elo_b: float) -> float:
    exponent =  max(-10.0, min(10.0, (elo_b - elo_a) / 400.0))
    return 1.0 / (1.0 +10.0 ** exponent)

#Used to regress stale ratings towards 1500: no decay on the first match
def apply_inactivity_decay(state: PlayerState, current_date: date,
                           last_match_date: date | None = None,
                           half_life_days: float = 730.0) -> None:
    """Gently regress stale ratings toward 1500; no decay on the first match."""
    last = last_match_date or state.last_match_date
    if last is None:
        return
    days = max(0, (current_date - last).days)
    if days <= 180:
        return
    factor = 0.5 ** ((days - 180) / half_life_days)
    state.elo_overall = 1500.0 + (state.elo_overall - 1500.0) * factor
    for surface in ("hard", "clay", "grass", "carpet"):
        attr = f"elo_{surface}"
        value = getattr(state, attr)
        setattr(state, attr, 1500.0 + (value - 1500.0) * factor)
    state.rating_deviation = min(350.0, state.rating_deviation + days * 0.15)

def update_elo(state_w: PlayerState, state_l: PlayerState, surface: str, k_w: float, k_l: float) -> None:
    surface = normalise_surface(surface)
    old_w, old_l = state_w.elo_overall, state_l.elo_overall
    exp_w = expected_score(old_w, old_l)
    state_w.elo_overall = old_w + k_w * (1.0 - exp_w)
    state_l.elo_overall = old_l + k_l * (0.0 - (1.0 - exp_w))

    attr = f"elo_{surface}"
    old_ws, old_ls = getattr(state_w, attr), getattr(state_l, attr)
    exp_ws = expected_score(old_ws, old_ls)
    setattr(state_w, attr, old_ws + k_w * (1.0 - exp_ws))
    setattr(state_l, attr, old_ls + k_l * (0.0 - (1.0 - exp_ws)))

    # Rating deviation contracts after evidence, with a conservative floor.
    state_w.rating_deviation = max(60.0, state_w.rating_deviation * 0.995)
    state_l.rating_deviation = max(60.0, state_l.rating_deviation * 0.995)

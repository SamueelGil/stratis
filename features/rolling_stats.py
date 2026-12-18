"""ROLLNG FORM helpers."""
from __future__ import annotations
from collections import deque
from statistics import mean


def win_rate(state, n: int | None = 10) -> float:
    values = list(state.recent_results)
    if n is not None:
        values = values[-n:]
    return (sum(values) / len(values)) if values else 0.0


def win_rate_pct(state, n: int | None = 10) -> float:
    return 100.0 * win_rate(state, n)


def rolling_avg(values, n: int = 10) -> float:
    selected = list(values)[-n:]
    return float(mean(selected)) if selected else 0.0


def update_rolling_stats(state, won: bool, aces: float | None = None) -> None:
    """Compatibility helper; PlayerState.add_record normally owns updates."""
    state.recent_results.append(int(won))
    if aces is not None:
        state.recent_aces.append(float(aces))

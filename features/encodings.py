"""ENCODINGS used by models."""
from __future__ import annotations

ROUND_ORDER = {
    "R128": 1, "R64": 2, "R32": 3, "R16": 4,
    "QF": 5, "SF": 6, "F": 7,
}
SURFACE_ORDER = {"hard": 1, "clay": 2, "grass": 3, "carpet": 4}
LEVEL_ORDER = {"G": 4, "M": 3, "A": 2, "B": 1, "C": 0, "S": -1}


def encode_round(round_name: str | None) -> int:
    return ROUND_ORDER.get((round_name or "").upper(), 0)


def encode_surface(surface: str | None) -> int:
    return SURFACE_ORDER.get((surface or "").strip().lower(), 0)


def encode_tourney_level(level: str | None) -> int:
    return LEVEL_ORDER.get((level or "").upper(), -1)


def encode_surface_round(surface: str | None, round_name: str | None) -> int:
    return encode_surface(surface) * 10 + encode_round(round_name)

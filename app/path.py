"""Ordered steps for the skills still missing."""

from __future__ import annotations

from app.gap import KNOWN_LEVEL

MINUTES_PER_LEVEL = 45
MINIMUM_MINUTES = 20


def minutes_for(level: int) -> int:
    """45 minutes for each level short of known, and never under 20."""
    missing_levels = max(0, KNOWN_LEVEL - level)
    return max(MINIMUM_MINUTES, missing_levels * MINUTES_PER_LEVEL)


def learning_path(gap: list[dict], levels: dict[int, int]) -> list[dict]:
    """Ancestors before descendants. Same depth is ordered by name."""
    ordered = sorted(gap, key=lambda item: (item["depth"], item["name"].casefold()))
    return [
        {
            "position": index,
            "id": item["id"],
            "name": item["name"],
            "reason": item["reason"],
            "minutes": minutes_for(levels.get(item["id"], 0)),
        }
        for index, item in enumerate(ordered, start=1)
    ]

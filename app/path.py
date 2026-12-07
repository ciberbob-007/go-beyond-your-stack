"""Ordered steps for the skills still missing."""

from __future__ import annotations

from app.gap import KNOWN_LEVEL

MINUTES_PER_LEVEL = 45
MINIMUM_MINUTES = 20


def minutes_for(level: int) -> int:
    """45 minutes for each level short of known, and never under 20."""
    missing_levels = max(0, KNOWN_LEVEL - level)
    return max(MINIMUM_MINUTES, missing_levels * MINUTES_PER_LEVEL)


def learning_path(
    gap: list[dict],
    levels: dict[int, int],
    skills: list[dict] | None = None,
) -> list[dict]:
    """Ancestors before descendants. Same depth is ordered by name."""
    by_id = {skill["id"]: skill for skill in skills} if skills else {}
    ordered = sorted(gap, key=lambda item: (item["depth"], item["name"].casefold()))
    steps = []
    for index, item in enumerate(ordered, start=1):
        minutes, note = _shorten(item["id"], minutes_for(levels.get(item["id"], 0)), levels, by_id)
        steps.append(
            {
                "position": index,
                "id": item["id"],
                "name": item["name"],
                "reason": item["reason"],
                "minutes": minutes,
                "note": note,
            }
        )
    return steps


def _shorten(
    skill_id: int,
    minutes: int,
    levels: dict[int, int],
    by_id: dict[int, dict],
) -> tuple[int, str]:
    """Cut a step in half when a parent or a sibling is already known."""
    skill = by_id.get(skill_id)
    if skill is None or skill["parent_id"] is None:
        return minutes, ""
    parent_id = skill["parent_id"]
    known = _known_name(parent_id, skill_id, levels, by_id)
    if known is None:
        return minutes, ""
    shorter = max(MINIMUM_MINUTES, minutes // 2)
    if shorter >= minutes:
        return minutes, ""
    return shorter, f"Shorter because you already know {known}"


def _known_name(
    parent_id: int,
    skill_id: int,
    levels: dict[int, int],
    by_id: dict[int, dict],
) -> str | None:
    parent = by_id.get(parent_id)
    if parent is not None and levels.get(parent_id, 0) >= KNOWN_LEVEL:
        return parent["name"]
    siblings = [
        other
        for other in by_id.values()
        if other["parent_id"] == parent_id
        and other["id"] != skill_id
        and levels.get(other["id"], 0) >= KNOWN_LEVEL
    ]
    if not siblings:
        return None
    siblings.sort(key=lambda other: (-levels[other["id"]], other["name"].casefold()))
    return siblings[0]["name"]

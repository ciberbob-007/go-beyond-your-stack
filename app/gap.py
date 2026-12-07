"""Gap analysis from skill names written in the goal."""

from __future__ import annotations

KNOWN_LEVEL = 3


def skill_ids_named_in_goal(goal: str, skills: list[dict]) -> set[int]:
    """Match whole skill names, including every copy. Java does not match inside JavaScript."""
    haystack = goal.casefold()
    occupied = [False] * len(haystack)
    found: set[int] = set()
    ordered = sorted(skills, key=lambda skill: len(skill["name"]), reverse=True)
    for skill in ordered:
        needle = skill["name"].casefold()
        if not needle:
            continue
        start = 0
        while True:
            index = haystack.find(needle, start)
            if index < 0:
                break
            end = index + len(needle)
            if not any(occupied[index:end]) and _bounded(haystack, index, end):
                found.add(skill["id"])
                for cursor in range(index, end):
                    occupied[cursor] = True
                start = end
            else:
                start = index + 1
    return found


def gap_for(
    goal: str,
    skills: list[dict],
    levels: dict[int, int],
    removed: set[int],
    added: set[int],
) -> list[dict]:
    """Skills still to learn.

    A skill named in the goal is required when it is below the known level.
    Ancestors below that level are required too, even when the named skill
    itself, or an ancestor in between, is already known. Removed ids stay out,
    and added ids stay in, including after the goal is saved again.
    """
    by_id = {skill["id"]: skill for skill in skills}
    parent_of = {skill["id"]: skill["parent_id"] for skill in skills}
    chosen: dict[int, dict] = {}

    def keep(skill_id: int, source: str, before: str | None, rank: int) -> None:
        current = chosen.get(skill_id)
        if current is not None and current["rank"] >= rank:
            return
        chosen[skill_id] = {"source": source, "before": before, "rank": rank}

    for skill_id in skill_ids_named_in_goal(goal, skills):
        skill = by_id[skill_id]
        if levels.get(skill_id, 0) < KNOWN_LEVEL:
            keep(skill_id, "goal", None, 3)
        parent_id = skill["parent_id"]
        while parent_id is not None:
            if levels.get(parent_id, 0) < KNOWN_LEVEL:
                keep(parent_id, "ancestor", skill["name"], 1)
            parent_id = parent_of[parent_id]

    for skill_id in added:
        if skill_id in by_id:
            keep(skill_id, "added", None, 2)

    for skill_id in removed:
        chosen.pop(skill_id, None)

    items = []
    for skill_id, item in chosen.items():
        skill = by_id[skill_id]
        items.append(
            {
                "id": skill_id,
                "name": skill["name"],
                "reason": _reason(item),
                "source": item["source"],
                "depth": _depth(skill_id, parent_of),
            }
        )
    items.sort(key=lambda item: (item["depth"], item["name"].casefold()))
    return items


def _reason(item: dict) -> str:
    if item["source"] == "goal":
        return "In your goal"
    if item["source"] == "added":
        return "Added by you"
    return f"Comes before {item['before']}"


def _depth(skill_id: int, parent_of: dict[int, int | None]) -> int:
    depth = 0
    seen: set[int] = set()
    while parent_of.get(skill_id) is not None and skill_id not in seen:
        seen.add(skill_id)
        skill_id = parent_of[skill_id]
        depth += 1
    return depth


def _bounded(text: str, start: int, end: int) -> bool:
    left_ok = start == 0 or not text[start - 1].isalnum()
    right_ok = end == len(text) or not text[end].isalnum()
    return left_ok and right_ok

"""Gap analysis from skill names written in the goal."""

from __future__ import annotations

import re

KNOWN_LEVEL = 3

# Everyday words that stand in for a skill already in the graph.
# Longer phrases are matched first, and a hit never lands inside another word.
_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("web site", ("HTML", "CSS", "JavaScript")),
    ("web page", ("HTML", "CSS", "JavaScript")),
    ("web app", ("HTML", "CSS", "JavaScript")),
    ("website", ("HTML", "CSS", "JavaScript")),
    ("webpage", ("HTML", "CSS", "JavaScript")),
    ("pictures", ("AWS S3",)),
    ("picture", ("AWS S3",)),
    ("photos", ("AWS S3",)),
    ("photo", ("AWS S3",)),
    ("images", ("AWS S3",)),
    ("image", ("AWS S3",)),
    ("cloud", ("AWS",)),
    ("front-end", ("HTML", "CSS", "JavaScript", "TypeScript", "React.js")),
    ("front end", ("HTML", "CSS", "JavaScript", "TypeScript", "React.js")),
    ("frontend", ("HTML", "CSS", "JavaScript", "TypeScript", "React.js")),
    ("react", ("React.js",)),
)

_LEVEL_WORDS: tuple[tuple[str, int], ...] = (
    ("beginner", 2),
    ("intermediate", 3),
    ("junior", 2),
    ("senior", 4),
    ("expert", 5),
    ("lead", 5),
    ("mid", 3),
    ("jr", 2),
    ("sr", 4),
)


def skill_ids_named_in_goal(goal: str, skills: list[dict]) -> set[int]:
    """Match whole skill names, including every copy. Java does not match inside JavaScript."""
    named, _aliased = _mentions(goal, skills)
    return named


def alias_ids_in_goal(goal: str, skills: list[dict]) -> set[int]:
    """Skill ids implied by an everyday word, after real skill names have taken their span."""
    _named, aliased = _mentions(goal, skills)
    return aliased


def skills_described(text: str, skills: list[dict]) -> list[tuple[int, int, float]]:
    """Skills named in a sentence, with one level and one span of years for the sentence."""
    named, aliased = _mentions(text, skills)
    found = named | aliased
    if not found:
        return []
    years = _stated_years(text)
    level = _stated_level(text, years)
    return [(skill_id, level, years) for skill_id in sorted(found)]


def _stated_years(text: str) -> float:
    match = re.search(r"(\d+(?:\.\d+)?)\s+years?\b", text.casefold())
    if match is None:
        return 1
    return float(match.group(1))


def _stated_level(text: str, years: float) -> int:
    folded = text.casefold()
    for word, level in _LEVEL_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", folded):
            return level
    return 3 if years >= 3 else 2


def _mentions(goal: str, skills: list[dict]) -> tuple[set[int], set[int]]:
    haystack = goal.casefold()
    occupied = [False] * len(haystack)
    named: set[int] = set()
    ordered = sorted(skills, key=lambda skill: len(skill["name"]), reverse=True)
    for skill in ordered:
        if _claim(haystack, occupied, skill["name"]):
            named.add(skill["id"])
    by_name = {skill["name"].casefold(): skill["id"] for skill in skills}
    aliased: set[int] = set()
    for phrase, targets in sorted(_ALIASES, key=lambda item: len(item[0]), reverse=True):
        if _claim(haystack, occupied, phrase):
            for target in targets:
                skill_id = by_name.get(target.casefold())
                if skill_id is not None and skill_id not in named:
                    aliased.add(skill_id)
    return named, aliased


def _claim(haystack: str, occupied: list[bool], phrase: str) -> bool:
    needle = phrase.casefold()
    if not needle:
        return False
    found = False
    start = 0
    while True:
        index = haystack.find(needle, start)
        if index < 0:
            break
        end = index + len(needle)
        if not any(occupied[index:end]) and _bounded(haystack, index, end):
            found = True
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

    for skill_id in alias_ids_in_goal(goal, skills):
        skill = by_id[skill_id]
        if levels.get(skill_id, 0) < KNOWN_LEVEL:
            keep(skill_id, "alias", None, 3)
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
    if item["source"] == "alias":
        return "Fits your goal"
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

from app.db import load_skills
from app.gap import gap_for
from app.path import learning_path, minutes_for


def _ids() -> dict[str, int]:
    return {skill["name"]: skill["id"] for skill in load_skills()}


def test_ancestors_come_before_descendants_and_minutes_follow_the_level_gap():
    ids = _ids()
    levels = {ids["JavaScript"]: 2}
    gap = gap_for("Learn Nest.js", load_skills(), levels, set(), set())
    steps = learning_path(gap, levels)
    assert [step["name"] for step in steps] == ["JavaScript", "Node.js", "Nest.js"]
    assert [step["minutes"] for step in steps] == [45, 135, 135]
    assert minutes_for(0) == 135
    assert minutes_for(3) == 20
    assert minutes_for(5) == 20


def test_an_added_known_skill_stays_on_the_path_at_the_minimum():
    ids = _ids()
    levels = {ids["Kubernetes"]: 4}
    gap = gap_for(
        "Learn Docker",
        load_skills(),
        levels,
        set(),
        {ids["Kubernetes"]},
    )
    steps = learning_path(gap, levels)
    assert [step["name"] for step in steps] == ["Docker", "Kubernetes"]
    by_name = {step["name"]: step["minutes"] for step in steps}
    assert by_name["Docker"] == 135
    assert by_name["Kubernetes"] == 20


def test_demo_path_order():
    from app.profile import DEMO_GOAL, DEMO_SKILLS

    ids = _ids()
    levels = {ids[name]: level for name, level, _years in DEMO_SKILLS}
    gap = gap_for(DEMO_GOAL, load_skills(), levels, set(), set())
    assert [step["name"] for step in learning_path(gap, levels)] == [
        "API",
        "Docker",
        "Python",
        "FastAPI",
        "PostgreSQL",
        "REST API",
    ]

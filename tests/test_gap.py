from app.db import load_skills
from app.gap import gap_for
from app.profile import DEMO_EXPERIENCE, DEMO_GOAL, DEMO_SKILLS


def _ids() -> dict[str, int]:
    return {skill["name"]: skill["id"] for skill in load_skills()}


def _names(goal: str, levels: dict[int, int] | None = None, removed=(), added=()) -> set[str]:
    gap = gap_for(goal, load_skills(), levels or {}, set(removed), set(added))
    return {item["name"] for item in gap}


def test_java_does_not_match_inside_javascript():
    assert _names("Learn JavaScript") == {"JavaScript"}


def test_missing_ancestors_are_included():
    assert _names("Learn Nest.js") == {"Nest.js", "Node.js", "JavaScript"}


def test_a_known_middle_ancestor_does_not_hide_the_parent():
    ids = _ids()
    levels = {ids["Node.js"]: 4}
    assert _names("Learn Nest.js", levels) == {"Nest.js", "JavaScript"}


def test_a_known_goal_skill_still_requires_missing_ancestors():
    ids = _ids()
    gap = gap_for("Learn FastAPI", load_skills(), {ids["FastAPI"]: 3}, set(), set())
    assert {item["name"] for item in gap} == {"Python"}
    assert gap[0]["reason"] == "Comes before FastAPI"


def test_every_copy_of_a_longer_name_stays_occupied():
    openai = gap_for("OpenAI API and OpenAI API", load_skills(), {}, set(), set())
    reasons = {item["name"]: item["reason"] for item in openai}
    assert "API" not in reasons
    assert reasons["OpenAI API"] == "In your goal"
    assert reasons["AI"] == "Comes before OpenAI API"

    aws = gap_for("AWS Lambda, then AWS Lambda", load_skills(), {}, set(), set())
    reasons = {item["name"]: item["reason"] for item in aws}
    assert reasons["AWS Lambda"] == "In your goal"
    assert reasons["AWS"] == "Comes before AWS Lambda"


def test_level_three_counts_as_known():
    ids = _ids()
    assert "Docker" not in _names("Learn Docker", {ids["Docker"]: 3})
    assert "Docker" in _names("Learn Docker", {ids["Docker"]: 2})


def test_demo_gap_uses_the_graph_and_skips_known_sql():
    ids = _ids()
    levels = {ids[name]: level for name, level, _years in DEMO_SKILLS}
    gap = gap_for(DEMO_GOAL, load_skills(), levels, set(), set())
    assert {item["name"] for item in gap} == {
        "Python",
        "FastAPI",
        "PostgreSQL",
        "Docker",
        "REST API",
        "API",
    }
    reasons = {item["name"]: item["reason"] for item in gap}
    assert reasons["Python"] == "In your goal"
    assert reasons["API"] == "Comes before REST API"
    assert DEMO_EXPERIENCE


def test_a_plain_sentence_still_points_at_skills():
    goal = "create a web site that allows us to saves my photos in the cloud"
    gap = gap_for(goal, load_skills(), {}, set(), set())
    reasons = {item["name"]: item["reason"] for item in gap}
    assert set(reasons) == {"HTML", "CSS", "JavaScript", "AWS", "AWS S3"}
    assert reasons["HTML"] == "Fits your goal"
    assert reasons["AWS S3"] == "Fits your goal"
    assert reasons["AWS"] == "Fits your goal"


def test_a_frontend_role_names_the_skills_on_that_path():
    names = _names("Senior Frontend Developer")
    assert names == {"HTML", "CSS", "JavaScript", "TypeScript", "React.js"}


def test_an_alias_does_not_match_inside_a_longer_word_or_skill():
    assert "AWS" not in _names("Learn cloudflare")
    cloud = gap_for("Learn Google Cloud", load_skills(), {}, set(), set())
    reasons = {item["name"]: item["reason"] for item in cloud}
    assert "AWS" not in reasons
    assert reasons["Google Cloud"] == "In your goal"
    assert reasons["DevOps"] == "Comes before Google Cloud"


def test_overrides_stick():
    ids = _ids()
    removed = {ids["Docker"]}
    added = {ids["Kubernetes"]}
    names = _names(DEMO_GOAL, removed=removed, added=added)
    assert "Docker" not in names
    assert "Kubernetes" in names

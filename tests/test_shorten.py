import re

from fastapi.testclient import TestClient

from app.main import app
from app.path import learning_path


def test_a_known_parent_cuts_the_step_in_half_and_names_itself():
    skills = [
        {"id": 1, "name": "SQL", "parent_id": None},
        {"id": 2, "name": "MySQL", "parent_id": 1},
        {"id": 3, "name": "PostgreSQL", "parent_id": 1},
    ]
    gap = [{"id": 3, "name": "PostgreSQL", "reason": "In your goal", "depth": 1}]
    step = learning_path(gap, {1: 3, 2: 5}, skills)[0]
    assert step["minutes"] == 67
    assert step["note"] == "Shorter because you already know SQL"
    assert step["name"] == "PostgreSQL"


def test_a_known_sibling_cuts_the_step_when_the_parent_is_not():
    skills = [
        {"id": 1, "name": "SQL", "parent_id": None},
        {"id": 2, "name": "MySQL", "parent_id": 1},
        {"id": 3, "name": "PostgreSQL", "parent_id": 1},
    ]
    gap = [
        {"id": 1, "name": "SQL", "reason": "Comes before PostgreSQL", "depth": 0},
        {"id": 3, "name": "PostgreSQL", "reason": "In your goal", "depth": 1},
    ]
    steps = learning_path(gap, {2: 4}, skills)
    by_name = {step["name"]: step for step in steps}
    assert [step["name"] for step in steps] == ["SQL", "PostgreSQL"]
    assert by_name["SQL"]["minutes"] == 135
    assert by_name["SQL"]["note"] == ""
    assert by_name["PostgreSQL"]["minutes"] == 67
    assert by_name["PostgreSQL"]["note"] == "Shorter because you already know MySQL"


def test_another_root_does_not_shorten_a_root():
    skills = [
        {"id": 1, "name": "Git", "parent_id": None},
        {"id": 2, "name": "Docker", "parent_id": None},
    ]
    gap = [{"id": 2, "name": "Docker", "reason": "In your goal", "depth": 0}]
    step = learning_path(gap, {1: 4}, skills)[0]
    assert step["minutes"] == 135
    assert step["note"] == ""


def test_halving_does_not_go_under_20_or_claim_a_cut():
    skills = [
        {"id": 1, "name": "SQL", "parent_id": None},
        {"id": 2, "name": "PostgreSQL", "parent_id": 1},
    ]
    gap = [{"id": 2, "name": "PostgreSQL", "reason": "Added by you", "depth": 1}]
    step = learning_path(gap, {1: 3, 2: 4}, skills)[0]
    assert step["minutes"] == 20
    assert step["note"] == ""


def test_the_demo_page_shortens_postgresql_and_keeps_it(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "short.db"))
    with TestClient(app) as client:
        page = client.post("/demo")
    path = page.text.split('id="path"', 1)[1]
    postgres = re.search(r'data-skill="PostgreSQL"[^>]*>', path)
    docker = re.search(r'data-skill="Docker"[^>]*>', path)
    assert postgres is not None and 'data-minutes="67"' in postgres.group(0)
    assert docker is not None and 'data-minutes="135"' in docker.group(0)
    assert "Shorter because you already know SQL" in path
    assert path.index("API") < path.index("PostgreSQL")

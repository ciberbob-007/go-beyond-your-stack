import re
import sqlite3

from fastapi.testclient import TestClient

from app.db import load_skills
from app.main import app


def _id(name: str) -> int:
    return next(skill["id"] for skill in load_skills() if skill["name"] == name)


def _path(page: str) -> str:
    return page.split('id="path"', 1)[1]


def test_marking_a_step_done_points_at_the_first_open_step(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "progress.db"))
    with TestClient(app) as client:
        client.post("/demo")
        marked = client.post(f"/path/{_id('Python')}/done")
        learned = marked.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
        gap = marked.text.split('id="gap"', 1)[1].split('id="path"', 1)[0]
        assert 'data-skill="Python"' in learned
        assert "level 3" in learned
        assert 'data-skill="Python"' not in gap
        assert re.search(r'data-skill="Python"[^>]*data-minutes="135"[^>]*data-done="yes"', _path(marked.text))
        assert "Next: API" in marked.text

        first = client.post(f"/path/{_id('API')}/done")
        learned = first.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
        gap = first.text.split('id="gap"', 1)[1].split('id="path"', 1)[0]
        assert 'data-skill="API"' in learned
        assert 'data-skill="Python"' in learned
        assert 'data-skill="API"' not in gap
        assert 'data-skill="Python"' not in gap
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', _path(first.text))
        assert re.search(r'data-skill="Python"[^>]*data-done="yes"', _path(first.text))
        assert "Next: Docker" in first.text


def test_progress_survives_a_gap_change(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "change.db"))
    with TestClient(app) as client:
        client.post("/demo")
        client.post(f"/path/{_id('API')}/done")
        client.post(f"/path/{_id('Python')}/done")
        changed = client.post(f"/gap/{_id('Docker')}/remove")
        path = _path(changed.text)
        learned = changed.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
        gap = changed.text.split('id="gap"', 1)[1].split('id="path"', 1)[0]
        assert 'data-skill="Docker"' not in path
        assert 'data-skill="API"' not in gap
        assert 'data-skill="Python"' not in gap
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', path)
        assert re.search(r'data-skill="Python"[^>]*data-done="yes"', path)
        assert 'data-skill="API"' in learned
        assert 'data-skill="Python"' in learned
        assert "Next: FastAPI" in changed.text

        added = client.post("/gap", data={"skill_id": _id("Kubernetes")})
        path = _path(added.text)
        assert re.search(r'data-skill="Kubernetes"[^>]*data-done="no"', path)
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', path)
        names = re.findall(r'data-skill="([^"]+)"', path)
        assert names.index("API") < names.index("Kubernetes")
        assert names.index("Python") < names.index("FastAPI")


def test_an_older_done_mark_leaves_the_path_and_the_gap(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "legacy.db"))
    with TestClient(app) as client:
        client.post("/demo")
        database = sqlite3.connect(tmp_path / "legacy.db")
        profile_id = database.execute("SELECT id FROM profiles").fetchone()[0]
        database.execute(
            "INSERT INTO progress (profile_id, skill_id) VALUES (?, ?)",
            (profile_id, _id("Python")),
        )
        database.commit()
        database.close()
        page = client.get("/dashboard")
    learned = page.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
    gap = page.text.split('id="gap"', 1)[1].split('id="path"', 1)[0]
    assert 'data-skill="Python"' in learned
    assert 'data-skill="Python"' not in gap
    assert re.search(r'data-skill="Python"[^>]*data-done="yes"', _path(page.text))


def test_unknown_step_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "bad-step.db"))
    with TestClient(app) as client:
        response = client.post("/path/999999/done", follow_redirects=False)
    assert response.status_code == 400

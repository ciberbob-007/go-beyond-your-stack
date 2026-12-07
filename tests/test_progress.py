import re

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
        path = _path(marked.text)
        assert re.search(r'data-skill="Python"[^>]*data-done="yes"', path)
        assert "Next: API" in marked.text

        first = client.post(f"/path/{_id('API')}/done")
        assert "Next: Docker" in first.text
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', _path(first.text))
        assert re.search(r'data-skill="Python"[^>]*data-done="yes"', _path(first.text))


def test_progress_survives_a_gap_change(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "change.db"))
    with TestClient(app) as client:
        client.post("/demo")
        client.post(f"/path/{_id('API')}/done")
        client.post(f"/path/{_id('Python')}/done")
        changed = client.post(f"/gap/{_id('Docker')}/remove")
        path = _path(changed.text)
        assert 'data-skill="Docker"' not in path
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', path)
        assert re.search(r'data-skill="Python"[^>]*data-done="yes"', path)
        assert "Next: FastAPI" in changed.text

        added = client.post("/gap", data={"skill_id": _id("Kubernetes")})
        path = _path(added.text)
        assert re.search(r'data-skill="Kubernetes"[^>]*data-done="no"', path)
        assert re.search(r'data-skill="API"[^>]*data-done="yes"', path)
        names = re.findall(r'data-skill="([^"]+)"', path)
        assert names.index("API") < names.index("Kubernetes")
        assert names.index("Python") < names.index("FastAPI")


def test_unknown_step_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "bad-step.db"))
    with TestClient(app) as client:
        response = client.post("/path/999999/done", follow_redirects=False)
    assert response.status_code == 400

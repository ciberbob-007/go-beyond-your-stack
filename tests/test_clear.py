import json

from fastapi.testclient import TestClient

from app.db import load_skills
from app.main import app

REASON = "Ship the API surface first, then the runtime and the container."
TASK = "Add one REST resource that lists books as JSON."
GOAL = "Publish a Python REST API with FastAPI, PostgreSQL, and Docker"


def _id(name: str) -> int:
    return next(skill["id"] for skill in load_skills() if skill["name"] == name)


def _section(page: str, start: str, end: str | None = None) -> str:
    chunk = page.split(start, 1)[1]
    if end is None:
        return chunk
    return chunk.split(end, 1)[0]


class _Body:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_clear_drops_the_question_and_keeps_the_skills(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "clear.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        client.post(f"/path/{_id('API')}/done")
        client.post("/gap", data={"skill_id": _id("Kubernetes")})
        graph = client.get("/dashboard")

        def respond(request, timeout):
            assert timeout == 5
            names = [
                item.split('"', 1)[0]
                for item in _section(graph.text, 'id="path-list"').split('data-skill="')[1:]
            ]
            order = [_id(name) for name in reversed(names)]
            content = json.dumps(
                {
                    "order": order,
                    "reason": REASON,
                    "task": TASK,
                    "task_skill_id": order[0],
                }
            )
            return _Body({"choices": [{"message": {"content": content}}]})

        monkeypatch.setattr("urllib.request.urlopen", respond)
        asked = client.post("/path/model")

        def explode(*args, **kwargs):
            raise AssertionError("model called")

        monkeypatch.setattr("urllib.request.urlopen", explode)
        cleared = client.post("/path/clear")
        empty = client.get("/dashboard?start=1")
        again = client.post(
            "/profile",
            data={
                "experience": "4 years building web applications",
                "goal_type": "project",
                "goal_text": GOAL,
            },
        )

    assert REASON in asked.text
    assert f"Next task: {TASK}" in asked.text
    assert 'action="/path/clear"' in asked.text
    assert cleared.status_code == 200
    assert cleared.url.path == "/"
    assert 'id="path"' not in cleared.text
    assert REASON not in cleared.text
    assert "agent unavailable" not in cleared.text
    assert 'action="/path/clear"' not in cleared.text
    assert 'name="goal_text" value=""' in empty.text
    assert '<textarea name="experience" rows="2"></textarea>' in empty.text
    assert 'id="profile-skills"' not in empty.text
    assert "No skills yet" in empty.text
    assert 'id="gap"' not in empty.text
    assert "Added by you" not in empty.text
    assert 'id="path"' not in empty.text
    path = _section(again.text, 'id="path"')
    assert 'data-skill="API"' in path
    assert 'data-done="yes"' not in path
    assert "Kubernetes" not in path


def test_clear_removes_a_failed_model_answer(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "failed.db"))

    def explode(*args, **kwargs):
        raise AssertionError("model called")

    monkeypatch.setattr("urllib.request.urlopen", explode)
    with TestClient(app) as client:
        client.post("/demo")
        client.post("/path/model", data={"simulate": "1"})
        cleared = client.post("/path/clear")
        board = client.get("/dashboard?start=1")

    assert cleared.url.path == "/"
    assert "agent unavailable" not in cleared.text
    assert 'id="path"' not in board.text
    assert 'id="gap"' not in board.text
    assert "No skills yet" in board.text
    assert 'id="profile-skills"' not in board.text


def test_clear_removes_skills_left_on_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "skills-only.db"))
    with TestClient(app) as client:
        client.post(
            "/profile/skills",
            data={"skill_id": _id("Git"), "level": 4, "years": 4},
        )
        offered = client.get("/dashboard")
        cleared = client.post("/path/clear")
        board = client.get("/dashboard?start=1")

    assert 'action="/path/clear"' in offered.text
    assert 'data-skill="Git"' in offered.text
    assert 'id="gap"' not in offered.text
    assert 'id="path"' not in offered.text
    assert cleared.url.path == "/"
    assert "No skills yet" in board.text
    assert 'id="profile-skills"' not in board.text


def test_clear_on_an_empty_page_stays_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "empty.db"))
    with TestClient(app) as client:
        page = client.post("/path/clear")
        board = client.get("/dashboard?start=1")

    assert page.status_code == 200
    assert page.url.path == "/"
    assert 'action="/path/clear"' not in page.text
    assert "No skills yet" in board.text
    assert 'id="path"' not in board.text
    assert 'id="gap"' not in board.text

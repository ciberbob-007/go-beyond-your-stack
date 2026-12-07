import json
import urllib.error

from fastapi.testclient import TestClient

from app.db import load_skills
from app.main import app

REASON = "Ship the API surface first, then the runtime and the container."
TASK = "Add one REST resource that lists books as JSON."


def _id(name: str) -> int:
    return next(skill["id"] for skill in load_skills() if skill["name"] == name)


def _path(page: str) -> str:
    return page.split('id="path"', 1)[1]


def _names(page: str) -> list[str]:
    import re

    return re.findall(r'data-skill="([^"]+)"', _path(page))


class _Body:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _completion(content: str) -> _Body:
    return _Body({"choices": [{"message": {"content": content}}]})


def _reversed(steps_page: str) -> str:
    names = _names(steps_page)
    order = [_id(name) for name in reversed(names)]
    return json.dumps({"order": order, "reason": REASON, "task": TASK})


def test_the_model_reorders_the_path_and_names_a_task(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "model.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        client.post(f"/path/{_id('Python')}/done")
        graph = client.get("/")

        def respond(request, timeout):
            assert timeout == 5
            assert request.get_header("Authorization") == "Bearer local-demo-key"
            return _completion(_reversed(graph.text))

        monkeypatch.setattr("urllib.request.urlopen", respond)
        page = client.post("/path/model")

    names = _names(page.text)
    assert names == list(reversed(_names(graph.text)))
    assert "1. REST API" in page.text
    assert REASON in page.text
    assert f"Next task: {TASK}" in page.text
    assert "Next: REST API" in page.text
    assert 'id="agent-notice"' not in page.text
    assert 'data-skill="Python"' in _path(page.text)
    assert 'data-done="yes"' in _path(page.text)
    assert "local-demo-key" not in page.text


def test_invalid_json_keeps_the_graph_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "invalid.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout: _completion("not json"))
    with TestClient(app) as client:
        client.post("/demo")
        page = client.post("/path/model")
    names = _names(page.text)
    assert names.index("API") < names.index("Docker")
    assert page.text.count("agent unavailable") == 1
    assert 'id="agent-task"' not in page.text


def test_an_unknown_id_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "unknown.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        graph = client.get("/")
        names = _names(graph.text)
        order = [_id(name) for name in names]
        order[0] = 999999

        def respond(request, timeout):
            return _completion(json.dumps({"order": order, "reason": REASON, "task": TASK}))

        monkeypatch.setattr("urllib.request.urlopen", respond)
        page = client.post("/path/model")
    shown = _names(page.text)
    assert shown == names
    assert "agent unavailable" in page.text
    assert REASON not in page.text


def test_a_failed_call_keeps_the_graph_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "down.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")

    def down(request, timeout):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("urllib.request.urlopen", down)
    with TestClient(app) as client:
        client.post("/demo")
        page = client.post("/path/model")
    names = _names(page.text)
    assert names[0] == "API"
    assert "agent unavailable" in page.text
    assert "connection refused" not in page.text


def test_simulate_uses_the_same_notice_without_calling(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "simulate.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")

    def forbidden(request, timeout):
        raise AssertionError("simulate must not call the model")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    with TestClient(app) as client:
        client.post("/demo")
        page = client.post("/path/model", data={"simulate": "1"})
    names = _names(page.text)
    assert names[0] == "API"
    assert page.text.count("agent unavailable") == 1
    assert 'id="agent-task"' not in page.text


def test_a_missing_key_does_not_call(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "nokey.db"))
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    def forbidden(request, timeout):
        raise AssertionError("a missing key must not call the model")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    with TestClient(app) as client:
        client.post("/demo")
        page = client.post("/path/model")
    assert _names(page.text)[0] == "API"
    assert "agent unavailable" in page.text


def test_loading_the_page_does_not_call_the_model(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "get.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")

    def forbidden(request, timeout):
        raise AssertionError("GET must not call the model")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    with TestClient(app) as client:
        client.post("/demo")
        page = client.get("/")
    assert page.status_code == 200
    assert "Next: API" in page.text


def test_a_gap_change_drops_a_stored_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "stale.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        graph = client.get("/")

        def respond(request, timeout):
            return _completion(_reversed(graph.text))

        monkeypatch.setattr("urllib.request.urlopen", respond)
        client.post("/path/model")
        changed = client.post(f"/gap/{_id('Docker')}/remove")
    names = _names(changed.text)
    assert "Docker" not in names
    assert names[0] == "API"
    assert 'id="agent-task"' not in changed.text
    assert 'id="agent-reason"' not in changed.text

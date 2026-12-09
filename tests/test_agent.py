import http.client
import json
import re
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
    return json.dumps(
        {"order": order, "reason": REASON, "task": TASK, "task_skill_id": order[0]}
    )


def test_the_model_reorders_the_path_and_names_a_task(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "model.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        graph = client.get("/dashboard")

        def respond(request, timeout):
            assert timeout == 5
            assert request.get_header("Authorization") == "Bearer local-demo-key"
            return _completion(_reversed(graph.text))

        monkeypatch.setattr("urllib.request.urlopen", respond)
        page = client.post("/path/model")
        moved = client.post(f"/path/{_id('REST API')}/done")

    names = _names(page.text)
    assert names == list(reversed(_names(graph.text)))
    assert "1. REST API" in page.text
    assert REASON in page.text
    assert f"Next task: {TASK}" in page.text
    assert "Next: REST API" in page.text
    assert 'id="agent-notice"' not in page.text
    assert "local-demo-key" not in page.text
    learned = moved.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
    gap = moved.text.split('id="gap"', 1)[1].split('id="path"', 1)[0]
    assert 'data-skill="REST API"' in learned
    assert 'data-skill="REST API"' not in gap
    assert re.search(r'data-skill="REST API"[^>]*data-done="yes"', _path(moved.text))
    assert "Next: PostgreSQL" in moved.text
    assert 'id="agent-task"' not in moved.text
    assert REASON in moved.text
    assert _names(moved.text)[0] == "REST API"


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
        graph = client.get("/dashboard")
        names = _names(graph.text)
        order = [_id(name) for name in names]
        order[0] = 999999

        def respond(request, timeout):
            return _completion(
                json.dumps(
                    {
                        "order": order,
                        "reason": REASON,
                        "task": TASK,
                        "task_skill_id": order[0],
                    }
                )
            )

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
        page = client.get("/dashboard")
    assert page.status_code == 200
    assert "Next: API" in page.text


def test_a_gap_change_drops_a_stored_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "stale.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        graph = client.get("/dashboard")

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


def test_an_unusable_model_body_keeps_the_graph_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "body.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        graph = client.get("/dashboard")
        replies = [
            _completion(_reversed(graph.text)),
            _Body({"choices": [{"message": {"content": None}}]}),
            _completion(_reversed(graph.text)),
            _Body({"choices": []}),
            http.client.IncompleteRead(b"partial"),
        ]

        def respond(request, timeout):
            reply = replies.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            return reply

        monkeypatch.setattr("urllib.request.urlopen", respond)
        ordered = client.post("/path/model")
        null_content = client.post("/path/model")
        ordered_again = client.post("/path/model")
        empty_choices = client.post("/path/model")
        truncated = client.post("/path/model")

    assert _names(ordered.text)[0] == "REST API"
    assert null_content.status_code == 200
    assert _names(null_content.text)[0] == "API"
    assert "agent unavailable" in null_content.text
    assert 'id="agent-task"' not in null_content.text
    assert _names(ordered_again.text)[0] == "REST API"
    assert empty_choices.status_code == 200
    assert _names(empty_choices.text)[0] == "API"
    assert "agent unavailable" in empty_choices.text
    assert truncated.status_code == 200
    assert _names(truncated.text)[0] == "API"
    assert "agent unavailable" in truncated.text
    assert "partial" not in truncated.text


def test_a_task_for_a_finished_skill_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "finished.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    with TestClient(app) as client:
        client.post("/demo")
        client.post(f"/path/{_id('Python')}/done")
        graph = client.get("/dashboard")
        order = [_id(name) for name in _names(graph.text)]

        def respond(request, timeout):
            return _completion(
                json.dumps(
                    {
                        "order": order,
                        "reason": REASON,
                        "task": TASK,
                        "task_skill_id": _id("Python"),
                    }
                )
            )

        monkeypatch.setattr("urllib.request.urlopen", respond)
        page = client.post("/path/model")
    assert _names(page.text) == _names(graph.text)
    assert "agent unavailable" in page.text
    assert 'id="agent-task"' not in page.text


def test_asking_the_model_builds_a_path_when_none_was_found(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "compose.db"))
    monkeypatch.setenv("LLM_API_KEY", "local-demo-key")
    html_id = _id("HTML")
    css_id = _id("CSS")

    def respond(request, timeout):
        assert timeout == 5
        sent = json.loads(request.data.decode())
        assert "Learn pottery" in sent["messages"][1]["content"]
        return _completion(
            json.dumps(
                {
                    "held": [{"id": html_id, "level": 2, "years": 1}],
                    "path": [css_id, html_id, 999999],
                    "reason": REASON,
                    "task": TASK,
                    "task_skill_id": css_id,
                }
            )
        )

    monkeypatch.setattr("urllib.request.urlopen", respond)
    with TestClient(app) as client:
        missed = client.post(
            "/profile",
            data={"experience": "none", "goal_type": "project", "goal_text": "Learn pottery"},
        )
        assert "No path was found for this goal." in missed.text
        page = client.post("/path/model")
    assert "No path was found for this goal." not in page.text
    assert REASON in page.text
    assert f"Next task: {TASK}" in page.text
    assert "No skills yet" in page.text
    assert 'id="profile-skills"' not in page.text
    path = _path(page.text)
    assert 'data-skill="CSS"' in path
    assert 'data-skill="HTML"' in path

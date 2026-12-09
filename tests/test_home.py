from fastapi.testclient import TestClient

from app.main import app


def test_home_shows_the_loaded_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "home.db"))
    with TestClient(app) as client:
        landing = client.get("/")
        dashboard = client.get("/dashboard?start=1")
        shown = client.post(
            "/profile",
            data={"experience": "", "goal_type": "project", "goal_text": "Learn FastAPI"},
        )
    assert landing.status_code == 200
    assert "100 skills in the graph" in landing.text
    assert 'href="/dashboard?start=1"' in landing.text
    assert 'id="path"' not in landing.text
    assert dashboard.status_code == 200
    assert "JavaScript" in dashboard.text
    assert "FastAPI" in dashboard.text
    assert 'class="tip-text"' in dashboard.text
    assert "Example: SQL at level 3 for 3 years." in dashboard.text
    assert "The model is not called." in dashboard.text
    assert 'id="path"' not in dashboard.text
    assert 'id="gap"' not in dashboard.text
    assert 'id="skill-hint"' not in dashboard.text
    assert "Example: add Kubernetes, or remove Docker." in shown.text
    assert 'id="path"' in shown.text
    assert 'id="gap"' in shown.text


def test_home_and_dashboard_follow_saved_data(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "routes.db"))
    with TestClient(app) as client:
        empty_home = client.get("/", follow_redirects=False)
        empty_board = client.get("/dashboard", follow_redirects=False)
        client.post(
            "/profile",
            data={"experience": "", "goal_type": "project", "goal_text": "Learn FastAPI"},
        )
        saved_home = client.get("/", follow_redirects=False)
        saved_board = client.get("/dashboard", follow_redirects=False)
    assert empty_home.status_code == 200
    assert empty_board.status_code == 302
    assert empty_board.headers["location"] == "/"
    assert saved_home.status_code == 302
    assert saved_home.headers["location"] == "/dashboard"
    assert saved_board.status_code == 200

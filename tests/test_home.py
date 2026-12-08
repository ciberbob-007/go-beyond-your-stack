from fastapi.testclient import TestClient

from app.main import app


def test_home_shows_the_loaded_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "home.db"))
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "100 skills in the graph" in response.text
    assert "JavaScript" in response.text
    assert "FastAPI" in response.text
    assert 'class="tip-text"' in response.text
    assert "Example: SQL at level 3 for 3 years." in response.text
    assert "Example: add Kubernetes, or remove Docker." in response.text
    assert "The model is not called." in response.text
    assert 'id="skill-hint"' not in response.text

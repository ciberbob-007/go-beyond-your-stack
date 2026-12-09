import re

from fastapi.testclient import TestClient

from app.db import load_skills
from app.main import app
from app.profile import DEMO_EXPERIENCE, DEMO_GOAL


def _id(name: str) -> int:
    return next(skill["id"] for skill in load_skills() if skill["name"] == name)


def test_demo_profile_persists_and_gap_edits_survive_a_resave(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "profile.db"))
    with TestClient(app) as client:
        first = client.post("/demo")
        assert first.status_code == 200
        assert DEMO_EXPERIENCE in first.text
        assert DEMO_GOAL in first.text
        assert 'id="profile-skills"' in first.text
        for name in ("JavaScript", "TypeScript", "Node.js", "React.js", "SQL", "Git"):
            assert f'data-skill="{name}"' in first.text
        for name in ("Python", "FastAPI", "PostgreSQL", "Docker", "REST API", "API"):
            assert f'data-skill="{name}"' in first.text.split('id="gap"', 1)[1]

        reloaded = client.get("/dashboard")
        assert DEMO_GOAL in reloaded.text

        without_docker = client.post(f"/gap/{_id('Docker')}/remove")
        gap = without_docker.text.split('id="gap"', 1)[1]
        assert 'data-skill="Docker"' not in gap
        assert 'data-skill="Python"' in gap

        with_kubernetes = client.post("/gap", data={"skill_id": _id("Kubernetes")})
        gap = with_kubernetes.text.split('id="gap"', 1)[1]
        assert 'data-skill="Kubernetes"' in gap

        saved = client.post(
            "/profile",
            data={
                "experience": DEMO_EXPERIENCE,
                "goal_type": "project",
                "goal_text": DEMO_GOAL,
            },
        )
        gap = saved.text.split('id="gap"', 1)[1]
        assert 'data-skill="Docker"' not in gap
        assert 'data-skill="Kubernetes"' in gap

        updated = client.post(
            "/profile/skills",
            data={"skill_id": _id("TypeScript"), "level": 5, "years": 6},
        )
        profile = updated.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
        assert "TypeScript" in profile
        assert "level 5" in profile
        assert "6 years" in profile

        removed = client.post(f"/profile/skills/{_id('Git')}/remove")
        profile = removed.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
        assert 'data-skill="Git"' not in profile


def test_known_fastapi_still_shows_python_on_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "known.db"))
    with TestClient(app) as client:
        client.post(
            "/profile",
            data={
                "experience": "4 years",
                "goal_type": "project",
                "goal_text": "Learn FastAPI",
            },
        )
        page = client.post(
            "/profile/skills",
            data={"skill_id": _id("FastAPI"), "level": 3, "years": 1},
        )
    gap = page.text.split('id="gap"', 1)[1]
    assert 'data-skill="Python"' in gap
    assert 'data-skill="FastAPI"' not in gap
    assert "Comes before FastAPI" in gap


def test_demo_path_is_on_the_page_and_an_empty_gap_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "path.db"))
    with TestClient(app) as client:
        empty = client.get("/dashboard?start=1")
        assert 'id="path"' not in empty.text
        assert 'id="gap"' not in empty.text

        demo = client.post("/demo")
        path = demo.text.split('id="path"', 1)[1]
        names = re.findall(r'data-skill="([^"]+)"', path)
        assert names == [
            "API",
            "Docker",
            "Python",
            "FastAPI",
            "PostgreSQL",
            "REST API",
        ]
        assert path.count('data-minutes="135"') == 5
        assert 'data-skill="PostgreSQL"' in path and 'data-minutes="67"' in path
        assert "The path is empty." not in path


def test_a_frontend_role_uses_the_junior_skill_already_named(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "frontend.db"))
    with TestClient(app) as client:
        page = client.post(
            "/profile",
            data={
                "experience": "html junior 1 year",
                "goal_type": "role",
                "goal_text": "Senior Frontend Developer",
            },
        )
    profile = page.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
    assert 'data-skill="HTML"' in profile
    assert "level 2" in profile
    assert "1 years" in profile
    path = page.text.split('id="path"', 1)[1]
    assert 'data-skill="HTML"' in path and 'data-minutes="45"' in path
    for name in ("CSS", "JavaScript", "TypeScript", "React.js"):
        assert f'data-skill="{name}"' in path
    assert "The path is empty." not in path


def test_a_new_goal_replaces_the_path_the_model_added(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "retarget.db"))
    with TestClient(app) as client:
        client.post(
            "/profile",
            data={"experience": "none", "goal_type": "project", "goal_text": "be a software developer"},
        )
        client.post("/gap", data={"skill_id": _id(".NET")})
        client.post("/gap", data={"skill_id": _id("DevOps")})
        changed = client.post(
            "/profile",
            data={
                "experience": "none",
                "goal_type": "project",
                "goal_text": "be a react software developer",
            },
        )
    gap = changed.text.split('id="gap"', 1)[1]
    assert 'data-skill=".NET"' not in gap
    assert 'data-skill="DevOps"' not in gap
    assert 'data-skill="React.js"' in gap
    assert 'data-skill="JavaScript"' in gap


def test_a_new_goal_leaves_out_skills_already_learned(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "known-goal.db"))
    with TestClient(app) as client:
        client.post(
            "/profile",
            data={"experience": "", "goal_type": "project", "goal_text": "Learn JavaScript"},
        )
        client.post(f"/path/{_id('JavaScript')}/done")
        changed = client.post(
            "/profile",
            data={
                "experience": "",
                "goal_type": "project",
                "goal_text": "be a react software developer",
            },
        )
    learned = changed.text.split('id="profile-skills"', 1)[1].split('id="gap"', 1)[0]
    path = changed.text.split('id="path"', 1)[1]
    assert 'data-skill="JavaScript"' in learned
    assert 'data-skill="JavaScript"' not in path
    assert 'data-skill="React.js"' in path


def test_unknown_skill_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "reject.db"))
    with TestClient(app) as client:
        response = client.post(
            "/profile/skills",
            data={"skill_id": 999999, "level": 3, "years": 1},
            follow_redirects=False,
        )
    assert response.status_code == 400

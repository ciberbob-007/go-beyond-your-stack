from app.db import connect, import_skills, init_db, load_skills, ordered_skills


def test_parents_are_ordered_before_children():
    skills = [
        {"id": 2, "name": "FastAPI", "parent_id": 1},
        {"id": 1, "name": "Python", "parent_id": None},
    ]
    assert [skill["name"] for skill in ordered_skills(skills)] == ["Python", "FastAPI"]


def test_skill_graph_imports_once(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "skills.db"))
    skills = load_skills()
    with connect() as connection:
        init_db(connection)
        assert import_skills(connection, skills) == 100
        assert import_skills(connection, skills) == 100
        parent = connection.execute(
            """
            SELECT parent.name AS name
            FROM skills AS child
            JOIN skills AS parent ON parent.id = child.parent_id
            WHERE child.name = 'FastAPI'
            """
        ).fetchone()
    assert parent["name"] == "Python"

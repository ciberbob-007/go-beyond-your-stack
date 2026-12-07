"""SQLite storage and the skill graph imported from skills.json."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def db_path() -> Path:
    override = os.environ.get("DATABASE_PATH")
    if override:
        return Path(override)
    return ROOT / "data" / "pathfinder.db"


def load_skills() -> list[dict]:
    return json.loads((ROOT / "skills.json").read_text())


def ordered_skills(skills: list[dict]) -> list[dict]:
    """Parents before children, so SQLite foreign keys accept the insert."""
    by_id = {skill["id"]: skill for skill in skills}
    ordered: list[dict] = []
    seen: set[int] = set()

    def visit(skill: dict) -> None:
        if skill["id"] in seen:
            return
        parent_id = skill["parent_id"]
        if parent_id is not None:
            visit(by_id[parent_id])
        seen.add(skill["id"])
        ordered.append(skill)

    for skill in skills:
        visit(skill)
    return ordered


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()


def init_db(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            parent_id INTEGER REFERENCES skills(id)
        )
        """
    )
    connection.commit()


def import_skills(connection: sqlite3.Connection, skills: list[dict]) -> int:
    existing = connection.execute("SELECT COUNT(*) AS n FROM skills").fetchone()["n"]
    if existing:
        return existing
    connection.executemany(
        "INSERT INTO skills (id, name, parent_id) VALUES (:id, :name, :parent_id)",
        ordered_skills(skills),
    )
    connection.commit()
    return len(skills)


def skill_stats(connection: sqlite3.Connection) -> dict:
    count = connection.execute("SELECT COUNT(*) AS n FROM skills").fetchone()["n"]
    rows = connection.execute(
        "SELECT id, name, parent_id FROM skills ORDER BY name"
    ).fetchall()
    children: dict[int, list[str]] = {}
    roots: list[dict] = []
    for row in rows:
        if row["parent_id"] is None:
            roots.append({"id": row["id"], "name": row["name"]})
        else:
            children.setdefault(row["parent_id"], []).append(row["name"])
    return {
        "count": count,
        "root_count": len(roots),
        "roots": [
            {"name": root["name"], "children": children.get(root["id"], [])}
            for root in roots
        ],
    }

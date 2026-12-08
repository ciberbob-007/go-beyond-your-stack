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
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            parent_id INTEGER REFERENCES skills(id)
        );

        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY,
            experience TEXT NOT NULL DEFAULT '',
            goal_type TEXT NOT NULL CHECK (goal_type IN ('role', 'project', 'stack')),
            goal_text TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS profile_skills (
            profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            skill_id INTEGER NOT NULL REFERENCES skills(id),
            level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 5),
            years REAL NOT NULL CHECK (years >= 0),
            PRIMARY KEY (profile_id, skill_id)
        );

        CREATE TABLE IF NOT EXISTS gap_overrides (
            profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            skill_id INTEGER NOT NULL REFERENCES skills(id),
            action TEXT NOT NULL CHECK (action IN ('add', 'remove')),
            PRIMARY KEY (profile_id, skill_id)
        );

        CREATE TABLE IF NOT EXISTS progress (
            profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
            skill_id INTEGER NOT NULL REFERENCES skills(id),
            PRIMARY KEY (profile_id, skill_id)
        );

        CREATE TABLE IF NOT EXISTS agent_plan (
            profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
            skill_order TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            task TEXT NOT NULL DEFAULT '',
            task_skill_id INTEGER NOT NULL DEFAULT 0,
            notice TEXT NOT NULL DEFAULT ''
        );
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

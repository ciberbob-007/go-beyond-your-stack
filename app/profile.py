"""The one local profile: skills, experience, and a goal."""

from __future__ import annotations

import sqlite3

from app.agent import arrange, clear_plan, load_plan
from app.gap import gap_for, skills_described
from app.path import learning_path, minutes_for
from app.progress import apply_progress, completed_ids

DEMO_GOAL = "Publish a Python REST API with FastAPI, PostgreSQL, and Docker"
DEMO_EXPERIENCE = "4 years building web applications"
DEMO_SKILLS = (
    ("JavaScript", 4, 4),
    ("TypeScript", 4, 3),
    ("Node.js", 4, 3),
    ("React.js", 3, 2),
    ("SQL", 3, 3),
    ("Git", 4, 4),
)


def save_goal(
    connection: sqlite3.Connection,
    experience: str,
    goal_type: str,
    goal_text: str,
) -> int:
    profile_id = ensure_profile(connection)
    previous = _profile_row(connection)
    connection.execute(
        """
        UPDATE profiles
        SET experience = ?, goal_type = ?, goal_text = ?
        WHERE id = ?
        """,
        (experience, goal_type, goal_text, profile_id),
    )
    if previous is None or previous["goal_text"] != goal_text:
        connection.execute("DELETE FROM gap_overrides WHERE profile_id = ?", (profile_id,))
        connection.execute("DELETE FROM agent_plan WHERE profile_id = ?", (profile_id,))
        connection.execute("DELETE FROM progress WHERE profile_id = ?", (profile_id,))
    _remember_experience(connection, profile_id, experience)
    connection.commit()
    return profile_id


def _remember_experience(connection: sqlite3.Connection, profile_id: int, experience: str) -> None:
    """Keep a skill the sentence names, unless the person already saved that skill."""
    if not experience.strip():
        return
    catalog = [
        {"id": row["id"], "name": row["name"]}
        for row in connection.execute("SELECT id, name FROM skills")
    ]
    held = {
        row["skill_id"]
        for row in connection.execute(
            "SELECT skill_id FROM profile_skills WHERE profile_id = ?",
            (profile_id,),
        )
    }
    for skill_id, level, years in skills_described(experience, catalog):
        if skill_id in held:
            continue
        connection.execute(
            """
            INSERT INTO profile_skills (profile_id, skill_id, level, years)
            VALUES (?, ?, ?, ?)
            """,
            (profile_id, skill_id, level, years),
        )


def upsert_skill(
    connection: sqlite3.Connection,
    skill_id: int,
    level: int,
    years: float,
) -> None:
    if level < 1 or level > 5:
        raise ValueError("Level must be from 1 to 5")
    if years < 0:
        raise ValueError("Years cannot be negative")
    _require_skill(connection, skill_id)
    profile_id = ensure_profile(connection)
    connection.execute(
        """
        INSERT INTO profile_skills (profile_id, skill_id, level, years)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (profile_id, skill_id)
        DO UPDATE SET level = excluded.level, years = excluded.years
        """,
        (profile_id, skill_id, level, years),
    )
    connection.commit()


def remove_skill(connection: sqlite3.Connection, skill_id: int) -> None:
    profile = _profile_row(connection)
    if profile is None:
        return
    connection.execute(
        "DELETE FROM profile_skills WHERE profile_id = ? AND skill_id = ?",
        (profile["id"], skill_id),
    )
    connection.execute(
        "DELETE FROM progress WHERE profile_id = ? AND skill_id = ?",
        (profile["id"], skill_id),
    )
    connection.commit()


def set_override(connection: sqlite3.Connection, skill_id: int, action: str) -> None:
    if action not in {"add", "remove"}:
        raise ValueError("Unknown gap action")
    _require_skill(connection, skill_id)
    profile_id = ensure_profile(connection)
    connection.execute(
        """
        INSERT INTO gap_overrides (profile_id, skill_id, action)
        VALUES (?, ?, ?)
        ON CONFLICT (profile_id, skill_id)
        DO UPDATE SET action = excluded.action
        """,
        (profile_id, skill_id, action),
    )
    connection.commit()


def clear_evaluation(connection: sqlite3.Connection) -> None:
    """Drop the question, the answer, and the skills entered for it."""
    profile = _profile_row(connection)
    if profile is None:
        return
    profile_id = profile["id"]
    connection.execute(
        """
        UPDATE profiles
        SET experience = ?, goal_text = ?
        WHERE id = ?
        """,
        ("", "", profile_id),
    )
    connection.execute(
        "DELETE FROM profile_skills WHERE profile_id = ?",
        (profile_id,),
    )
    connection.execute(
        "DELETE FROM gap_overrides WHERE profile_id = ?",
        (profile_id,),
    )
    connection.execute(
        "DELETE FROM progress WHERE profile_id = ?",
        (profile_id,),
    )
    clear_plan(connection, profile_id)


def load_demo(connection: sqlite3.Connection) -> None:
    profile_id = ensure_profile(connection)
    connection.execute(
        """
        UPDATE profiles
        SET experience = ?, goal_type = 'project', goal_text = ?
        WHERE id = ?
        """,
        (DEMO_EXPERIENCE, DEMO_GOAL, profile_id),
    )
    connection.execute("DELETE FROM profile_skills WHERE profile_id = ?", (profile_id,))
    connection.execute("DELETE FROM gap_overrides WHERE profile_id = ?", (profile_id,))
    for name, level, years in DEMO_SKILLS:
        row = connection.execute(
            "SELECT id FROM skills WHERE name = ?",
            (name,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Demo skill {name} is not in the graph")
        connection.execute(
            """
            INSERT INTO profile_skills (profile_id, skill_id, level, years)
            VALUES (?, ?, ?, ?)
            """,
            (profile_id, row["id"], level, years),
        )
    clear_plan(connection, profile_id)


def page_context(connection: sqlite3.Connection, skill_count: int) -> dict:
    all_skills = [
        {"id": row["id"], "name": row["name"]}
        for row in connection.execute("SELECT id, name FROM skills ORDER BY name")
    ]
    profile = _profile_row(connection)
    if profile is None:
        return {
            "count": skill_count,
            "experience": "",
            "goal_type": "project",
            "goal_text": "",
            "profile_skills": [],
            "gap": [],
            "path": [],
            "next_step": None,
            "agent_reason": "",
            "agent_task": "",
            "agent_notice": "",
            "all_skills": all_skills,
        }

    held = connection.execute(
        """
        SELECT skills.id AS id, skills.name AS name,
               profile_skills.level AS level, profile_skills.years AS years
        FROM profile_skills
        JOIN skills ON skills.id = profile_skills.skill_id
        WHERE profile_skills.profile_id = ?
        ORDER BY skills.name
        """,
        (profile["id"],),
    ).fetchall()
    levels = {row["id"]: row["level"] for row in held}
    done_ids = completed_ids(connection, profile["id"])
    recorded_levels = dict(levels)
    for skill_id in done_ids:
        levels[skill_id] = max(levels.get(skill_id, 0), 3)
    overrides = connection.execute(
        "SELECT skill_id, action FROM gap_overrides WHERE profile_id = ?",
        (profile["id"],),
    ).fetchall()
    graph = [
        {"id": row["id"], "name": row["name"], "parent_id": row["parent_id"]}
        for row in connection.execute("SELECT id, name, parent_id FROM skills")
    ]
    removed = {row["skill_id"] for row in overrides if row["action"] == "remove"} | done_ids
    added = {row["skill_id"] for row in overrides if row["action"] == "add"} - done_ids
    gap = gap_for(
        profile["goal_text"],
        graph,
        levels,
        removed,
        added,
    )
    path_gap = list(gap)
    present = {item["id"] for item in path_gap}
    parent_of = {skill["id"]: skill["parent_id"] for skill in graph}
    by_id = {skill["id"]: skill for skill in graph}
    for skill_id in done_ids:
        if skill_id in present or skill_id not in by_id:
            continue
        path_gap.append(
            {
                "id": skill_id,
                "name": by_id[skill_id]["name"],
                "reason": "Learned",
                "source": "done",
                "depth": _skill_depth(skill_id, parent_of),
            }
        )
    path, next_step = apply_progress(
        learning_path(path_gap, levels, graph),
        done_ids,
    )
    path, agent_reason, agent_task, agent_notice = arrange(path, load_plan(connection, profile["id"]))
    for step in path:
        if step["id"] not in done_ids:
            continue
        prior = recorded_levels.get(step["id"], 0)
        if prior >= 3:
            prior = 0
        step["minutes"] = minutes_for(prior)
    next_step = next((step for step in path if not step["done"]), None)
    known = {row["id"] for row in held}
    held = list(held)
    for skill_id in sorted(done_ids):
        if skill_id in known or skill_id not in by_id:
            continue
        held.append({"id": skill_id, "name": by_id[skill_id]["name"], "level": 3, "years": 0})
    held.sort(key=lambda row: row["name"].casefold())
    return {
        "count": skill_count,
        "experience": profile["experience"],
        "goal_type": profile["goal_type"],
        "goal_text": profile["goal_text"],
        "profile_skills": [
            {
                "id": row["id"],
                "name": row["name"],
                "level": row["level"],
                "years": _format_years(row["years"]),
            }
            for row in held
        ],
        "gap": gap,
        "path": path,
        "next_step": next_step,
        "agent_reason": agent_reason,
        "agent_task": agent_task,
        "agent_notice": agent_notice,
        "all_skills": all_skills,
    }


def ensure_profile(connection: sqlite3.Connection) -> int:
    profile = _profile_row(connection)
    if profile is not None:
        return profile["id"]
    cursor = connection.execute(
        """
        INSERT INTO profiles (experience, goal_type, goal_text)
        VALUES ('', 'project', '')
        """
    )
    connection.commit()
    return int(cursor.lastrowid)


def _profile_row(connection: sqlite3.Connection) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT id, experience, goal_type, goal_text FROM profiles ORDER BY id LIMIT 1"
    ).fetchone()


def _require_skill(connection: sqlite3.Connection, skill_id: int) -> None:
    row = connection.execute("SELECT id FROM skills WHERE id = ?", (skill_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown skill")


def _skill_depth(skill_id: int, parent_of: dict[int, int | None]) -> int:
    depth = 0
    seen: set[int] = set()
    while parent_of.get(skill_id) is not None and skill_id not in seen:
        seen.add(skill_id)
        skill_id = parent_of[skill_id]
        depth += 1
    return depth


def _format_years(years: float) -> str:
    if float(years).is_integer():
        return str(int(years))
    return f"{years:g}"

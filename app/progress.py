"""Done marks live on the skill, not on the step's position."""

from __future__ import annotations

import sqlite3


def completed_ids(connection: sqlite3.Connection, profile_id: int) -> set[int]:
    rows = connection.execute(
        "SELECT skill_id FROM progress WHERE profile_id = ?",
        (profile_id,),
    ).fetchall()
    return {row["skill_id"] for row in rows}


def mark_done(connection: sqlite3.Connection, skill_id: int) -> None:
    """Treat the step as learned: keep it on the profile and drop it from the gap."""
    from app.profile import ensure_profile

    row = connection.execute("SELECT id FROM skills WHERE id = ?", (skill_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown skill")
    profile_id = ensure_profile(connection)
    current = connection.execute(
        """
        SELECT level, years FROM profile_skills
        WHERE profile_id = ? AND skill_id = ?
        """,
        (profile_id, skill_id),
    ).fetchone()
    level = 3 if current is None else max(int(current["level"]), 3)
    years = 0 if current is None else current["years"]
    connection.execute(
        """
        INSERT INTO profile_skills (profile_id, skill_id, level, years)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (profile_id, skill_id)
        DO UPDATE SET level = excluded.level, years = excluded.years
        """,
        (profile_id, skill_id, level, years),
    )
    connection.execute(
        "DELETE FROM gap_overrides WHERE profile_id = ? AND skill_id = ?",
        (profile_id, skill_id),
    )
    connection.execute(
        """
        INSERT INTO progress (profile_id, skill_id)
        VALUES (?, ?)
        ON CONFLICT (profile_id, skill_id) DO NOTHING
        """,
        (profile_id, skill_id),
    )
    connection.commit()


def apply_progress(steps: list[dict], done_ids: set[int]) -> tuple[list[dict], dict | None]:
    """Keep done marks that still belong on this path. Next is the first open step."""
    marked = []
    for step in steps:
        item = dict(step)
        item["done"] = step["id"] in done_ids
        marked.append(item)
    nxt = next((step for step in marked if not step["done"]), None)
    return marked, nxt

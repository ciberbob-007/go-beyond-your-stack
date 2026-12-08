"""Ask a model to reorder the current path. A failed call keeps the graph order."""

from __future__ import annotations

import http.client
import json
import os
import sqlite3
import urllib.request

NOTICE = "agent unavailable"
TIMEOUT_SECONDS = 5


class AgentFailure(Exception):
    """The model call cannot be used. The graph path still stands."""


def load_plan(connection: sqlite3.Connection, profile_id: int) -> dict | None:
    row = connection.execute(
        """
        SELECT skill_order, reason, task, task_skill_id, notice
        FROM agent_plan
        WHERE profile_id = ?
        """,
        (profile_id,),
    ).fetchone()
    if row is None:
        return None
    order = [int(part) for part in row["skill_order"].split(",") if part]
    return {
        "order": order,
        "reason": row["reason"],
        "task": row["task"],
        "task_skill_id": row["task_skill_id"],
        "notice": row["notice"],
    }


def save_plan(
    connection: sqlite3.Connection,
    profile_id: int,
    order: list[int],
    reason: str,
    task: str,
    task_skill_id: int,
    notice: str,
) -> None:
    connection.execute(
        """
        INSERT INTO agent_plan (profile_id, skill_order, reason, task, task_skill_id, notice)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (profile_id)
        DO UPDATE SET
            skill_order = excluded.skill_order,
            reason = excluded.reason,
            task = excluded.task,
            task_skill_id = excluded.task_skill_id,
            notice = excluded.notice
        """,
        (
            profile_id,
            ",".join(str(skill_id) for skill_id in order),
            reason,
            task,
            task_skill_id,
            notice,
        ),
    )
    connection.commit()


def clear_plan(connection: sqlite3.Connection, profile_id: int) -> None:
    connection.execute("DELETE FROM agent_plan WHERE profile_id = ?", (profile_id,))
    connection.commit()


def arrange(steps: list[dict], plan: dict | None) -> tuple[list[dict], str, str, str]:
    """Apply a stored order only when it is exactly the current path."""
    if plan is None:
        return steps, "", "", ""
    order = plan["order"]
    current = [step["id"] for step in steps]
    if order and set(order) == set(current) and len(order) == len(current):
        by_id = {step["id"]: step for step in steps}
        ordered = []
        for index, skill_id in enumerate(order, start=1):
            step = dict(by_id[skill_id])
            step["position"] = index
            ordered.append(step)
        next_open = next((step for step in ordered if not step["done"]), None)
        task = plan["task"] if next_open and next_open["id"] == plan["task_skill_id"] else ""
        return ordered, plan["reason"], task, ""
    return steps, "", "", plan["notice"]


def propose(steps: list[dict], simulate: bool) -> dict:
    """Return order, reason, and task. Every rejection raises AgentFailure."""
    try:
        if simulate or not steps:
            raise AgentFailure()
        key = _env("LLM_API_KEY").strip()
        if not key:
            raise AgentFailure()
        base = _env("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = _env("LLM_MODEL", "gpt-4o-mini")
        request = urllib.request.Request(
            f"{base}/chat/completions",
            data=json.dumps(_payload(model, steps)).encode(),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = json.loads(response.read().decode())
        content = body["choices"][0]["message"]["content"]
        return _accepted(json.loads(_json_text(content)), steps)
    except AgentFailure:
        raise
    except (
        AttributeError,
        IndexError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        http.client.HTTPException,
    ):
        raise AgentFailure() from None


def _payload(model: str, steps: list[dict]) -> dict:
    return {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You reorder a learning path. Reply with JSON only, no markdown: "
                    '{"order": [<skill id integers>], "reason": "<why this order>", '
                    '"task": "<one concrete task>", "task_skill_id": <skill id>}. '
                    "order must list each given id once and no other id. "
                    "task_skill_id is the first skill in order whose done is false, and task is for that skill. "
                    "If every skill is done, task is empty and task_skill_id is 0."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    [
                        {"id": step["id"], "name": step["name"], "done": _is_done(step)}
                        for step in steps
                    ]
                ),
            },
        ],
    }


def _is_done(step: dict) -> bool:
    if "done" in step:
        return bool(step["done"])
    return False


def _env(name: str, default: str = "") -> str:
    if name in os.environ:
        return os.environ[name]
    return default


def _json_text(content: object) -> str:
    if not isinstance(content, str):
        raise AgentFailure()
    text = content.strip()
    if not text.startswith("```"):
        return text
    lines = text.splitlines()[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _accepted(parsed: object, steps: list[dict]) -> dict:
    if not isinstance(parsed, dict):
        raise AgentFailure()
    try:
        order = parsed["order"]
        reason = parsed["reason"]
    except KeyError:
        raise AgentFailure() from None
    if not isinstance(order, list) or not order:
        raise AgentFailure()
    if any(isinstance(skill_id, bool) or not isinstance(skill_id, int) for skill_id in order):
        raise AgentFailure()
    current = [step["id"] for step in steps]
    if set(order) != set(current) or len(order) != len(current):
        raise AgentFailure()
    if not isinstance(reason, str) or not reason.strip():
        raise AgentFailure()
    done = {step["id"] for step in steps if _is_done(step)}
    first_open = next((skill_id for skill_id in order if skill_id not in done), None)
    if first_open is None:
        return {"order": order, "reason": reason.strip(), "task": "", "task_skill_id": 0}
    try:
        task = parsed["task"]
        task_skill_id = parsed["task_skill_id"]
    except KeyError:
        raise AgentFailure() from None
    if isinstance(task_skill_id, bool) or not isinstance(task_skill_id, int):
        raise AgentFailure()
    if task_skill_id != first_open:
        raise AgentFailure()
    if not isinstance(task, str) or not task.strip():
        raise AgentFailure()
    return {
        "order": order,
        "reason": reason.strip(),
        "task": task.strip(),
        "task_skill_id": task_skill_id,
    }

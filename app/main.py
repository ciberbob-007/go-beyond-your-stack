"""Learning path service."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.agent import NOTICE, AgentFailure, compose, propose, save_plan
from app.db import connect, import_skills, init_db, load_skills, skill_stats
from app.gap import skills_described
from app.profile import (
    clear_evaluation,
    ensure_profile,
    load_demo,
    page_context,
    remove_skill,
    save_goal,
    set_override,
    upsert_skill,
)
from app.progress import mark_done

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))
GOAL_TYPES = {"role", "project", "stack"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect() as connection:
        init_db(connection)
        import_skills(connection, load_skills())
    yield


app = FastAPI(title="Learning path", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


def _home_context(connection) -> dict:
    stats = skill_stats(connection)
    return page_context(connection, stats["count"])


def _profile_has_data(connection) -> bool:
    row = connection.execute(
        "SELECT goal_text, experience FROM profiles ORDER BY id LIMIT 1"
    ).fetchone()
    if row and (row["goal_text"].strip() or row["experience"].strip()):
        return True
    count = connection.execute("SELECT COUNT(*) AS n FROM profile_skills").fetchone()["n"]
    return bool(count)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with connect() as connection:
        if _profile_has_data(connection):
            return RedirectResponse("/dashboard", status_code=302)
        count = skill_stats(connection)["count"]
    return templates.TemplateResponse(request, "landing.html", {"count": count})


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, start: str = ""):
    with connect() as connection:
        if start != "1" and not _profile_has_data(connection):
            return RedirectResponse("/", status_code=302)
        context = _home_context(connection)
    return templates.TemplateResponse(request, "index.html", context)


@app.post("/profile")
def update_profile(
    experience: str = Form(""),
    goal_type: str = Form("project"),
    goal_text: str = Form(""),
):
    if goal_type not in GOAL_TYPES:
        raise HTTPException(status_code=400, detail="Unknown goal type")
    goal = goal_text.strip()
    with connect() as connection:
        row = connection.execute(
            "SELECT goal_text FROM profiles ORDER BY id LIMIT 1"
        ).fetchone()
        had_goal = bool(row and row["goal_text"])
        skill_count = connection.execute("SELECT COUNT(*) AS n FROM profile_skills").fetchone()["n"]
        save_goal(connection, experience.strip(), goal_type, goal)
    target = "/dashboard#path"
    if goal and not had_goal and skill_count == 0:
        target = "/dashboard?skills=1#path"
    return RedirectResponse(target, status_code=303)


@app.post("/profile/skills")
def add_profile_skill(
    skill_id: int = Form(...),
    level: int = Form(...),
    years: float = Form(...),
    continue_prompt: str = Form("", alias="continue"),
):
    with connect() as connection:
        try:
            upsert_skill(connection, skill_id, level, years)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    target = "/dashboard?skills=1" if continue_prompt == "1" else "/dashboard"
    return RedirectResponse(target, status_code=303)


@app.post("/profile/skills/{skill_id}/remove")
def remove_profile_skill(skill_id: int):
    with connect() as connection:
        remove_skill(connection, skill_id)
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/gap")
def add_gap_skill(skill_id: int = Form(...)):
    with connect() as connection:
        try:
            set_override(connection, skill_id, "add")
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/gap/{skill_id}/remove")
def remove_gap_skill(skill_id: int):
    with connect() as connection:
        try:
            set_override(connection, skill_id, "remove")
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/path/model")
def reshape_path(simulate: str = Form("")):
    with connect() as connection:
        profile_id = ensure_profile(connection)
        context = page_context(connection, skill_stats(connection)["count"])
        steps = context["path"]
        try:
            if steps:
                result = propose(steps, simulate == "1")
                save_plan(
                    connection,
                    profile_id,
                    result["order"],
                    result["reason"],
                    result["task"],
                    result["task_skill_id"],
                    "",
                )
            else:
                drafted = compose(
                    context["goal_text"],
                    context["experience"],
                    context["all_skills"],
                    simulate == "1",
                )
                _apply_draft(connection, drafted, context["experience"], context["all_skills"])
                rebuilt = page_context(connection, skill_stats(connection)["count"])["path"]
                if not rebuilt:
                    raise AgentFailure()
                first = rebuilt[0]["id"]
                save_plan(
                    connection,
                    profile_id,
                    [step["id"] for step in rebuilt],
                    drafted["reason"],
                    drafted["task"],
                    first if drafted["task"] else 0,
                    "",
                )
        except AgentFailure:
            save_plan(connection, profile_id, [], "", "", 0, NOTICE)
    return RedirectResponse("/dashboard", status_code=303)


def _apply_draft(connection, drafted: dict, experience: str, catalog: list[dict]) -> None:
    """Save a held skill only when the experience names it. The path is what is still to learn."""
    profile_id = ensure_profile(connection)
    named = {skill_id for skill_id, _level, _years in skills_described(experience, catalog)}
    stored = {
        row["skill_id"]: row["level"]
        for row in connection.execute(
            "SELECT skill_id, level FROM profile_skills WHERE profile_id = ?",
            (profile_id,),
        )
    }
    for item in drafted["held"]:
        if item["id"] not in named or item["id"] in stored:
            continue
        upsert_skill(connection, item["id"], item["level"], item["years"])
        stored[item["id"]] = item["level"]
    for skill_id in drafted["path"]:
        if stored.get(skill_id, 0) >= 3:
            continue
        set_override(connection, skill_id, "add")


@app.post("/path/clear")
def clear_path():
    with connect() as connection:
        clear_evaluation(connection)
    return RedirectResponse("/", status_code=303)


@app.post("/path/{skill_id}/done")
def complete_step(skill_id: int):
    with connect() as connection:
        try:
            mark_done(connection, skill_id)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/demo")
def demo():
    with connect() as connection:
        load_demo(connection)
    return RedirectResponse("/dashboard#path", status_code=303)

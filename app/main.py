"""Learning path service."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.db import connect, import_skills, init_db, load_skills, skill_stats

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect() as connection:
        init_db(connection)
        import_skills(connection, load_skills())
    yield


app = FastAPI(title="Learning path", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with connect() as connection:
        stats = skill_stats(connection)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "count": stats["count"],
            "root_count": stats["root_count"],
            "roots": stats["roots"],
        },
    )

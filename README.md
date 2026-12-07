# Learning path

A service that takes a developer's current skills and a goal — a role, a project, or a new stack — and returns a learning path they can walk step by step.

**Stack built in:** Python (FastAPI, Jinja2, SQLite).

Home stack: TypeScript (Node.js). Distance: close.

## Run locally

Requires Python 3.13.

```bash
uv sync --extra dev
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000

Without uv:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

The database is created at `data/pathfinder.db` on first start. The 100 skills in `skills.json` are imported then. Delete that file to load the graph again.

```bash
uv run pytest
```

## Where this is

The page loads the skill graph, stores one local profile, shows the gap for the goal, and lists an ordered path. Marking a step done keeps that mark on the skill. Ask the model to reorder that same path and to name a task for the first step. If the call fails, the JSON is unusable, or a skill id is not on the path, the page keeps the graph order and shows "agent unavailable". The same notice appears from "Simulate a failed model call".

The model reads `LLM_API_KEY` from the environment. `LLM_BASE_URL` defaults to `https://api.openai.com/v1` and `LLM_MODEL` defaults to `gpt-4o-mini`. The names are listed in `.env.example`. The key is not stored in this repo. Without a key, the page still loads and the path stays in graph order.

Still to build, and to show on screen in the demo:

| Capability | It must |
|---|---|
| Shorter step | A step gets shorter when a parent or a sibling is already strong, and the page says why. It stays on the path. |

No keys or tokens belong in this repo. Submit before Wed 9 Dec, 09:00 CET.

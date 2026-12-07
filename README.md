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

The page loads the skill graph, stores one local profile, shows the gap for the goal, and lists an ordered path. A skill at level 3 or above counts as known. Parents come before the skills that depend on them. Each step takes 45 minutes for every level still short of 3, and at least 20 minutes. Add and remove on the gap are kept when the goal is saved again, and the path follows that gap.

Still to build, and to show on screen in the demo:

| Capability | It must |
|---|---|
| Progress check | Tell when a step is done, what comes next, and what happens if the path changes. |
| Agent feature | An LLM does real work in the service, and the service still responds when that call fails. |

No keys or tokens belong in this repo. Submit before Wed 9 Dec, 09:00 CET.

# Learning path

A local service that takes the skills a developer already has and one goal, then shows the gap and an ordered path they can walk one step at a time.

**Stack built in:** Python (FastAPI, Jinja2, SQLite).

Home stack: TypeScript (Node.js). Distance: close.

## What it does

One local profile. No accounts.

- **Skills.** Each skill has a level from 1 to 5 and a number of years. Level 3 or higher counts as known.
- **Experience.** A short note. If it names a skill from the graph, that skill is saved. "none" does not add skills.
- **Goal.** One sentence. The old role / project / stack choice is not used.
- **Gap.** Skills the goal still needs, including a parent that is not yet known. It appears only after a goal is saved.
- **Path.** The gap in graph order, parents first. Each level still short of 3 takes 45 minutes, and a step is at least 20 minutes. A new goal lists only what is still to learn. A skill already at level 3, or already marked done, is not put on that new path.
- **Done.** Marking a step done keeps it on the path, removes it from the gap, and adds it to the skills you have at level 3. The minutes on that step stay what they were.
- **Model.** Asking the model is manual. If the goal already has a path, the model may reorder those same skills and name one task. If no path was found, it may choose skills to learn from the same 100-skill graph. It does not invent skills, and it does not add skills you have unless the experience names them. If the call fails, the page still loads and shows "agent unavailable". **Simulate a failed model call** does the same on purpose.

A step is shorter when its parent, or a sibling under that parent, is already level 3 or higher. The page names that skill. The step stays on the path.

`/` is the landing when nothing is saved. With a goal, skills, or an experience note, `/` opens the dashboard. An empty `/dashboard` returns to the landing. **What do you want to reach?** opens the dashboard so a goal can be set.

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
uv run --locked pytest
```

## Model

The app does not read a dotenv file. Export these in the shell. The names are listed in `.env.example`.

- `LLM_API_KEY` — required for a real model call. Leave it unset and the page still loads.
- `LLM_BASE_URL` — defaults to `https://api.openai.com/v1`.
- `LLM_MODEL` — defaults to `gpt-4o-mini`.

The key is not stored in this repo. No keys or tokens belong in this repo.

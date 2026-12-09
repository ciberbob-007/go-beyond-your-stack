# Learning path

A local service that takes the skills a developer already has and one goal, then shows the gap and an ordered path they can walk one step at a time.

**Stack built in:** Python (FastAPI, Jinja2, SQLite).

Home stack: TypeScript (Node.js). Distance: close.

One local profile. No accounts. The interface is a landing page and a dashboard.

## What it does

- **Skills you have.** Each skill has a level from 1 to 5 and a number of years. Level 3 or higher counts as known. Add them by hand, or let a note do it: if the experience names a skill from the graph, that skill is saved. "none" does not add skills.
- **Goal.** One sentence. Saving it stores the experience and builds the gap and the path. The model is not called.
- **Gap.** The skills that sentence still needs, including a parent that is not yet known. It appears only after a goal is saved. A known skill stays out.
- **Path.** The gap in graph order, parents first. Each level still short of 3 takes 45 minutes, and a step is at least 20 minutes. The page names the next open step. A new goal lists only what is still to learn. A skill already at level 3, or already marked done, stays off that new path.
- **Progress.** Marking a step done keeps it on the path, removes it from the gap, and adds it to the skills you have at level 3. The minutes on that step stay what they were. The next step is the first one that is not done.
- **Model, when you ask.** The call is a separate action. If the goal already has a path, the model may reorder those same skills and name one task. If no path was found, the page says "No path was found for this goal." Asking then may choose skills to learn from the same 100-skill graph. It does not invent skills, and it does not add skills you have unless the experience names them. If the call fails, the key is missing, the JSON is unusable, or a skill id is not allowed, the page still loads, keeps the graph order, and shows "agent unavailable". **Simulate a failed model call** does the same on purpose.

A step is shorter when its parent, or a sibling under that parent, is already level 3 or higher. The page names that skill. The step stays on the path.

`/` is the landing when nothing is saved. With a goal, skills, or an experience note, `/` opens the dashboard. An empty `/dashboard` returns to the landing. **What do you want to reach?** opens the dashboard so a goal can be set. **Reset** clears the profile and returns to the landing. The skill graph stays.

Decisions are in [`.worklog/README.md`](.worklog/README.md). The conversations that built this service are in [`agent-files/`](agent-files/). Each folder is one chat. Home paths, email addresses, and account ids are removed.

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

## Walk through it

**Load demo profile** fills one goal, "Publish a Python REST API with FastAPI, PostgreSQL, and Docker", and six known skills: JavaScript, TypeScript, Node.js, React.js, SQL, and Git. The gap and the path come from the names in that sentence. PostgreSQL is shorter because SQL is already level 3.

From there:

1. Read the skills, the gap, and the path. The next step is the first one that is not done.
2. **Mark done** on a step. It stays on the path, leaves the gap, and shows up under skills you have.
3. **Ask the model** to reorder that path and name one task. The buttons wait until the call returns.
4. **Simulate a failed model call**. The path stays in graph order and the page shows "agent unavailable".
5. **Reset** to start from the landing again.

A goal that names no skill in the graph leaves the path empty until you ask the model.

## Model

The app does not read a dotenv file. Export these in the shell. The names are listed in `.env.example`.

- `LLM_API_KEY` — required for a real model call. Leave it unset and the page still loads.
- `LLM_BASE_URL` — defaults to `https://api.openai.com/v1`.
- `LLM_MODEL` — defaults to `gpt-4o-mini`.

The key is not stored in this repo. No keys or tokens belong in this repo.

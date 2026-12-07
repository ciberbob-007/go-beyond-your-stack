---
name: demo-guardrails
description: >
  Keeps the learning-path demo safe and cheap. Use when adding or changing the
  learning path, progress, an LLM or agent call, SQL, Jinja templates, secrets,
  or HTTP timeouts. Requires a short timeout and a page that still renders when
  the model fails, the API key only from the environment, model output treated
  as data, parents ordered before children in memory, and progress stored as
  one row per skill.
---

# Demo guardrails

This service is one local FastAPI process, one profile, and about 100 skills. The demo still has to show the page when the model call fails. `tests/test_guardrails.py` already fails CI for the checks below that can be seen in the current code. Follow the same rules when adding the path, progress, or the agent call.

## Security

- Read the API key with `os.environ`. Do not write it into source, `skills.json`, tests, the Jinja context, logs, or exception text. If the variable is missing, render the page anyway.
- Call the model with a timeout of a few seconds. Catch connection, HTTP, and parse errors. `home` still returns 200 with the profile, the gap, and the path, plus one plain status such as "agent unavailable".
- Treat the model reply as data. Accept a suggested skill only when its id already exists. Render prose with `{{ }}`. Do not use `|safe` or `Markup`. Do not put the reply into SQL.
- Keep SQL as a literal string with `?` or `:name` placeholders. Do not build a query with an f-string or by concatenating a form value.

## Performance

- Order the learning path in Python from the gap already in memory. A parent comes before its child. Do not add a query per step.
- Store progress as one small table keyed by `(profile_id, skill_id)`, same shape as `gap_overrides`. Do not copy the whole skill graph into that table.
- Build the page from SQLite first, then call the model. A slow call must not be the only way the page exists.
- Leave the 100-skill reads, the dropdowns, and the connection-per-request as they are. Do not add a cache, a pool, or an index for the demo.

## Check

After a change that touches these paths, run:

```bash
uv run --locked pytest tests/test_guardrails.py
```

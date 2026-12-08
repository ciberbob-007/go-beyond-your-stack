# Work log

Record the decisions that shaped your solution, and why you made them. Pick real choices you had to weigh, not every small step. Judges and reviewers read this alongside your code, demo and agent files.

Keep it short: a few lines per field is enough. Don't put your name or other personal details in this file.

## Linking decisions to your git history

Every decision must be traceable in your commits. Follow these three rules:

1. **Give each decision an ID**: `D1`, `D2`, `D3`, and so on, in the order you make them.
2. **Log it when you make it.** Add the entry to this file in the same commit as the first code that carries the decision out, or in an earlier commit. Don't write the log at the end.
3. **Tag every commit that carries the decision out** with a trailer on the last line of the commit message:

   ```
   Add retry wrapper for outbound HTTP calls

   Decision: D4
   ```

   A commit that carries out more than one decision gets one trailer line per decision.

Don't squash, rebase or force-push your history, because that removes the link between this log and your code.

Check your links before you submit:

```
git log --grep="Decision: D4" --oneline
git log --oneline -- .worklog/README.md
```

The first command should list the commits for that decision. The second should show this file growing over the five days, not appearing in one commit at the end.

## About your build

| | |
|---|---|
| Stack you built in | Python (FastAPI, Jinja2, SQLite) |
| Interface (API, CLI, UI, other) | UI, one page served by the app |
| Coding agent(s) and model(s) | Cursor, Grok 4.7 |
| LLM used in the agent feature | OpenAI-compatible chat completions. The key is `LLM_API_KEY` in the environment. The model defaults to gpt-4o-mini. |
| Extensions built, if any | A step is shorter when its parent or a sibling is already level 3 or higher. The step stays on the path. |

## Decisions

### D1. Build the service in Python with FastAPI and SQLite

- **When:** day 4
- **Area:** architecture
- **Context:** Home stack is TypeScript (Node.js) and the assigned distance is close, so the legal choices are Python and PHP. The service still has to show a profile, a gap, a path, progress, and an agent feature, including a failed LLM call. The demo is a three-minute screen recording.
- **Options considered:** PHP, the other close-distance stack. A Python command-line tool instead of a page.
- **Choice:** One Python process: FastAPI, Jinja2, and SQLite. The skill graph is imported into SQLite when the process starts. The interface is a single page.
- **Why:** Python is inside the assigned distance, and one process can carry every capability the video has to show. SQLite needs no extra service and keeps data local. A page is what a screen recording can walk through in three minutes. Trade-off: PHP was equally allowed, and this shape has no login and no deploy.
- **Agent's role:** I asked for a plan from the starter kit and the distance. The agent recommended Python and scaffolded the app, the skill import, and this entry. I chose Python, then checked that the page loads the 100 skills from skills.json.
- **Commits:** `cc9b1d4`
- **Looking back:** Too early to revisit. The trade-off I accept for now is a single local user and no accounts.

### D2. Compute the gap from skill names in the goal

- **When:** day 4
- **Area:** data
- **Context:** The graph is a taxonomy, not a list of roles. The gap has to start from it, treat level 3 as already known, include missing ancestors, and keep skills the person adds or removes.
- **Options considered:** A curated bundle of skills for each demo goal. Asking the LLM which skills a goal needs.
- **Choice:** A skill is required when its name appears in the goal. Ancestors below level 3 are required too, even if an ancestor in between is already known. Add and remove are stored per skill and applied again after every save. One local profile holds the skills, levels, years, an experience note, and a goal of type role, project, or stack. The LLM stays out of this step.
- **Why:** The demo goal can name Python, FastAPI, PostgreSQL, REST API, and Docker, and the gap falls out of the graph. API appears because REST API sits under it. SQL stays out because it is already level 3. A bundle would be a second source of truth. The agent is a later decision, and the gap has to exist when that call fails. Trade-off: a goal that does not name a skill from the graph produces an empty gap until the person adds one.
- **Agent's role:** I asked for the gap to start from the graph and to survive edits. The agent proposed name matching plus ancestor expansion, and I kept the LLM out of this step. I checked the demo gap against the story: Python, FastAPI, PostgreSQL, Docker, REST API, and API, without SQL.
- **Commits:** `24823bf`, `acd9087`
- **Looking back:** The decision stands. The first cut skipped ancestors when the named skill was already known, and name matching stopped after the first copy of a longer name. Both are fixed in review. Goals that do not name a graph skill still need a way in, and that belongs with the agent feature.

### D3. Order the path by the graph and time each step from the level gap

- **When:** day 4
- **Area:** data
- **Context:** The gap is a set of missing skills. The page has to show a path: what comes first, and how long each step takes. The agent that can argue about the order is a later story, and the path has to exist when that call fails.
- **Options considered:** Ask the model to order the steps and invent the durations. Give every missing skill one fixed hour.
- **Choice:** Ancestors come before descendants. Skills at the same depth are ordered by name. A step takes 45 minutes for each level still short of 3, and never less than 20 minutes. The path is the current gap, so an empty gap is an empty path and the page says so.
- **Why:** The order falls out of the same tree as the gap, so a parent is never scheduled after the skill that needs it. The duration is visible and stable for the demo. Trade-off: the order does not yet account for what the person already knows in a neighboring skill, and it does not fit a 20-minute slot except as a floor.
- **Agent's role:** I asked for a path the video can walk without a model. The agent set the order from depth and the 45-minute rule from the level gap. I checked the demo order: API, Docker, and Python before FastAPI, PostgreSQL, and REST API, each at 135 minutes.
- **Commits:** `234214f`
- **Looking back:** Too early to revisit. Marking a step done, and keeping that when the path changes, is the next story.

### D4. Store progress on the skill id

- **When:** day 4
- **Area:** data
- **Context:** A person can mark a step done, the page has to name what is next, and editing the gap must not wipe a finished skill that is still on the path.
- **Options considered:** Store the done mark on the step's position. Clear every done mark whenever the gap changes.
- **Choice:** One row per finished skill, keyed by profile and skill. The next step is the first step on the current path that has no row. A skill that leaves the path disappears from the page. A skill that stays, or comes back, keeps the mark. A new skill enters in graph order, unmarked.
- **Why:** Positions move when the gap changes, so a position would point at a different skill. Trade-off: a finished skill that leaves the path keeps a hidden row until it returns.
- **Agent's role:** I asked for progress that survives a gap edit. The agent stored one row per skill and derived the next step from the current path. I checked that marking Python done still leaves API as next, and that removing Docker drops that step without clearing API or Python.
- **Commits:** `bcc016e`
- **Looking back:** Too early to revisit. The model that reorders the path has to keep these marks.

### D5. Let a model reorder the path, and keep the graph order when it cannot

- **When:** day 4
- **Area:** agent
- **Context:** The path already has a stable order. A model has to do real work on it, and the page still has to render when the call fails, the JSON is bad, or an id is not on the path.
- **Options considered:** Let the model invent skills and durations. Call the model while building the page, so a slow call is the only way the path exists.
- **Choice:** The page is built from SQLite first. A separate action asks the model to reorder the current path and to name one task for the first step. The reply is accepted only when its ids are exactly the current path. Anything else, including a missing key and the simulate button, raises the same failure and the page shows the graph order with the notice "agent unavailable". The key is read from the environment.
- **Why:** The model can argue about order without becoming a second source of skills. The demo can show the failure on purpose, through the same handler as a real outage. Trade-off: the model cannot add a skill the goal did not already require.
- **Agent's role:** I asked for a reorder that stays inside the gap and a page that still works when the call fails. The agent kept the graph order as the fallback and used one failure handler for a bad response and the simulate button. I checked a reversed demo path with a task, then the simulate button returning API first and the notice.
- **Commits:** `4c10f18`, `ba3b2e3`
- **Looking back:** Too early to revisit. Shortening a step when a nearby skill is already strong is the remaining story.

### D6. Shorten a step when a parent or a sibling is already known

- **When:** day 4
- **Area:** data
- **Context:** The path times every missing level the same way. A person who already knows SQL should not spend the full block on PostgreSQL, and the step still has to stay on the path.
- **Options considered:** Drop the step when a nearby skill is known. Shorten every root because some other root is known.
- **Choice:** If the parent is level 3 or higher, the step takes half the time, and never under 20 minutes. If the parent is not known, a sibling under that same parent can do it. The page names the skill. A root has no parent here, so another root does not shorten it.
- **Why:** PostgreSQL and SQL are the same branch, and the demo already has SQL at level 3. Dropping the step would hide work that is still new. Treating every root as a sibling would shorten Docker because Git is known. Trade-off: the cut is one half, not a judgment of how close the two skills are.
- **Agent's role:** I asked for a shorter step that stays on the path and says why. The agent halved the minutes when a parent or a sibling is already known, and left roots alone. I checked the demo: PostgreSQL is 67 minutes because of SQL, and Docker stays at 135.
- **Commits:** `6fee11a`
- **Looking back:** Too early to revisit.

### D7. Clear the evaluation back to an empty page

- **When:** day 5
- **Area:** interface
- **Context:** After a goal and a model answer, the page has no way to start another question. Load demo replaces the profile. A new goal leaves the old answer, the added gap skills, and the done marks in place.
- **Options considered:** Clear only the model answer and keep the goal. Keep the entered skills so they do not have to be typed again.
- **Choice:** Clear removes the experience note, the entered skills, the goal text, the gap overrides, the done marks, and the stored model answer, including "agent unavailable". The 100-skill graph stays in the dropdowns. Clear does not call the model.
- **Why:** Another question should start from the same empty page as the first visit. Keeping the skills made the next evaluation look like the previous one. Trade-off: the skills have to be entered again, or the demo loaded again.
- **Agent's role:** I asked for a reset after an evaluation. The agent dropped the experience, the entered skills, the question, the overrides, the progress, and the model answer. I checked that Clear leaves the page with no skills, an empty experience field, and an empty path, and that it does not call the model.
- **Commits:** `38bf38d`, `c44e799`, `6babef6`
- **Looking back:** Too early to revisit.

### D8. Name level, years, and the gap on the page

- **When:** day 5
- **Area:** interface
- **Context:** The skill form shows two bare numbers. Level 3 is the line between known and missing, and years is how long the skill has been used. The gap hint names the rule and not an example.
- **Options considered:** Leave the numbers with only an accessible name. Explain the scale in the work log and not on the page.
- **Choice:** The form labels the fields Skill, Level, and Years. The longer explanation is a hover on a question mark, not a paragraph. Level runs from 1 (just started) to 5 (could teach it), and level 3 or higher stays out of the gap. Years is time spent with the skill. The gap hover uses the demo story: a goal that names REST API also adds API, and SQL at level 3 stays out. Save goal and Ask the model say what they do: the first builds the path without a model, and the second is the only model call.
- **Why:** A person can fill the form without guessing which number is which, and the page stays short until they ask. Trade-off: the explanation is hidden until the pointer or the keyboard reaches the mark.
- **Agent's role:** I asked for a hint on level, years, and the gap, with an example, and then for that hint to appear on hover. The agent put the labels on the fields and the examples in the hover. I checked that the empty page keeps both examples in the hover text and that the fields read Skill, Level, and Years.
- **Commits:** `079332e`, `43db9ad`
- **Looking back:** Too early to revisit.

## Anything else

Optional: known limitations, shortcuts you took because of the five-day window, or what you'd build next.

# RailSahiyog API

Python FastAPI service: journey search, and later seat-check orchestration (streamed with Server-Sent Events) (DECISIONS.md R1-Q3, R2-Q3, R4-Q2). The search runs in the Rust core (`crates/search-core`), loaded as the `railsahiyog_search` module through PyO3. The timetable ingest lives in `railsahiyog_api.timetable`.

```sh
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install ../../crates/search-py             # the search core (needs Rust)
pip install -e ".[dev]"
python -m railsahiyog_api.timetable.build --gtfs ../../data/raw/<feed>.zip   # see data/README.md
uvicorn railsahiyog_api.main:app --reload      # http://localhost:8000/docs
pytest
ruff check . && ruff format --check .
mypy
```

## Endpoints

- `GET /health`: status, versions, and the loaded timetable version.
- `GET /search?from=&to=&date=`: direct and one-change journeys (stage 1). `from` and `to` take a station code (`NDLS`) or a city name or alias (`Delhi`, `Bombay`); a code in capitals names one station even when a city has the same name (`PUNE` is Pune Jn, `Pune` is every Pune station). Optional: `depart_after` and `depart_before` (`HH:MM`, a leave-between window, default the whole day), `max_changes` (0 or 1 for now), `max_wait_minutes` (0 to 1440, default 360), `sort` (`best`, `fastest`, `fewest_changes`, `shortest_wait`), `limit` (default 10, R3-Q2) and `offset` for "Show more". Times in the answer are IST (`+05:30`). Unknown places give 404; same origin and destination, or a date outside the timetable, give 422; no timetable loaded gives 503.

Each journey card lists its legs (train, category, whether it is unreserved, the day the train started), and for each change the recommended station plus other stations where the same two trains can be changed (RESEARCH.md 9.4), with tight connections flagged (R1-Q9).

Settings come from `RAILSAHIYOG_*` environment variables; copy `.env.example` to `.env` for local use. `RAILSAHIYOG_TIMETABLE_PATH` points at the build (default `../../data/build/timetable.json.gz`, which fits running from this folder). The server keeps no personal data (R2-Q5).

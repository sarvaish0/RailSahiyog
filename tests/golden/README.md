# Golden routes

The golden set proves the search is correct (DECISIONS.md R3-Q9): 30 to 50 real routes with hand-checked answers, run in CI on every pull request. Each case is one JSON file in `cases/`. Cases must cover journeys crossing midnight, multi-day trains, weekday-only trains, cross-station changes in the same city, and max-wait edge cases (RESEARCH.md 9.1).

Until the search engine exists (stage 1), the runner only checks that every case file is well formed. Once the engine is wired in, it runs each query and compares the result with `expect`.

Case format (see `cases/_example.json`, which the runner skips because its name starts with `_`):

| Field | Meaning |
|---|---|
| `id` | Short unique name |
| `description` | What the case tests and why |
| `tags` | Any of `midnight`, `multi-day`, `weekday-only`, `cross-station`, `max-wait`, `direct` |
| `timetable_version` | Timetable build the answer was checked against |
| `query` | `from`, `to` (station codes or city names), `date`, optional `depart_after` / `depart_before`, `max_changes`, `max_wait_minutes` |
| `expect.must_include` | Journeys that must appear: each a list of legs `{train, board, alight}` |
| `expect.must_exclude` | Journeys that must not appear |
| `checked_by`, `source` | Who verified the answer and against what (official timetable page, etc.) |

```sh
pip install pytest
pytest tests/golden
```

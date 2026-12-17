# Golden routes

The golden set proves the search is correct (DECISIONS.md R3-Q9): real routes with hand-checked answers, run in CI on every pull request. Each case is one JSON file in `cases/`. The target is 30 to 50 cases covering journeys crossing midnight, multi-day trains, weekday-only trains, cross-station changes in the same city, and max-wait edge cases (RESEARCH.md 9.1). Stage 1 added 13 and stage 2 nine more (22): two, three and four changes, changes across midnight and at 0 minutes, a cross-station change inside a multi-change journey, and 955-minute overnight waits either side of the cap.

There are two kinds of test here:

- `test_golden_routes.py` checks each case file is well formed, then runs its query through the API's search engine and checks `expect`. A journey counts as offered if a card shows it, including any of the card's alternative change stations.
- `test_oracle.py` runs random station pairs (plus a few city pairs) through the engine and through `oracle.py`, a slow brute-force search written separately from the Rust code, and requires the same Pareto set of (departure, arrival, changes). It covers direct and one-change journeys. A second test does the same for two to four changes against `MultiOracle`, a memoised recursion that never assumes an earlier arrival is better (so the max-wait trap of RESEARCH.md 9.1 cannot hide a journey); it is slower, so it uses 8 pairs.

Both need the timetable build (`data/README.md`) and the API installed. Without the build they skip; with `RAILSAHIYOG_REQUIRE_TIMETABLE=1` (set in CI) they fail instead. A case whose `timetable_version` differs from the build's feed version fails, so answers get re-checked when the feed changes.

**Status of the cases:** each was checked against the pinned GTFS feed by the engine and the brute-force oracle together. On 18 Dec 2026 every train in the set was also checked against the official NTES Train Schedule pages: numbers, stations and running days all match, five trains have changed times since the feed, and one journey (`mao-ghy-four-changes`, via 12134) no longer holds on today's timetable. See `docs/launch/golden-routes-official-check.md`. The cases stay pinned to the feed, so expect that case to fail when the feed is refreshed.

Case format (see `cases/_example.json`, which the runner skips because its name starts with `_`):

| Field | Meaning |
|---|---|
| `id` | Short unique name, same as the file name |
| `description` | What the case tests and why |
| `tags` | Any of `midnight`, `multi-day`, `weekday-only`, `cross-station`, `max-wait`, `direct`, `one-change`, `multi-change`, `tight`, `city`, `filtered` |
| `timetable_version` | Feed version the answer was checked against |
| `query` | `from`, `to` (station codes or city names), `date`, optional `depart_after` / `depart_before` (`HH:MM`), `max_changes`, `max_wait_minutes` |
| `expect.must_include` | Journeys that must appear: each a list of legs `{train, board, alight}` |
| `expect.must_exclude` | Journeys that must not appear |
| `expect.empty` | Optional; `true` when the query must offer nothing at all |
| `checked_by`, `source` | Who verified the answer and against what |

```sh
pip install ./crates/search-py ./services/api pytest
pytest tests/golden
```

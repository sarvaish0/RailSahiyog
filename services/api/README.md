# RailSahiyog API

Python FastAPI service: journey search, and seat-check orchestration streamed with Server-Sent Events (DECISIONS.md R1-Q3, R2-Q3, R4-Q2). The search runs in the Rust core (`crates/search-core`), loaded as the `railsahiyog_search` module through PyO3. The timetable ingest lives in `railsahiyog_api.timetable`.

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

- `GET /health`: status, versions, the loaded timetable version and the seat provider.
- `GET /search?from=&to=&date=`: journey cards, at once. `from` and `to` take a station code (`NDLS`) or a city name or alias (`Delhi`, `Bombay`); a code in capitals names one station even when a city has the same name (`PUNE` is Pune Jn, `Pune` is every Pune station). Optional: `depart_after` and `depart_before` (`HH:MM`, a leave-between window, default the whole day), `max_changes` (0 to 4, default 1), `max_wait_minutes` (0 to 1440, default 360), `sort` (`best`, `fastest`, `fewest_changes`, `shortest_wait`), `reserved_only` (`true` searches without passenger, MEMU, DEMU and EMU trains, R1-Q5; the engine searches a second copy of the timetable, so it finds the best reserved journeys rather than filtering), `limit` (default 10, R3-Q2), `offset` for "Show more", and `class` (preferred class for seat checks: `1A`, `2A`, `3A`, `3E`, `SL`, `CC`, `EC`, `2S`; default `3A`). Times in the answer are IST (`+05:30`). Unknown places give 404; same origin and destination, a date outside the timetable or more than 4 changes give 422; no timetable loaded gives 503.
- `GET /stations`: every station as `[code, name, latitude, longitude, trains calling there]` and every city with its aliases and station codes, for the web app's offline station picker and map. Sent with an `ETag` of the timetable version (answers `304` to `If-None-Match`) and `Cache-Control: max-age=3600`; about 125 KB gzipped. Responses over 1 KB are gzipped; Server-Sent Events never are.
- `GET /search/stream?…`: the same query as Server-Sent Events: a `journeys` event with the `/search` body, then one `seat` event per leg of the cards marked `seat_check: "auto"`, then `done` with the budget left.
- `GET /seats/stream?leg=<seat_key>&leg=…&class=3A`: the "Check seats" button, up to 10 legs: one `seat` event per leg, then `done`. Each key is checked against the timetable (that train, both stations in order, running that day) before any request is spent.
- `GET /seats/status`: provider, whether results are sample data, whether automatic checks are on, and requests left per provider.

Each journey card lists its legs (train, category, whether it is unreserved, the day the train started, its `seat_key` and `booking` state), and for each change the recommended station plus other stations where the same two trains can be changed (RESEARCH.md 9.4), with tight connections flagged (R1-Q9). On the "Best" sort the first page always includes the fastest journey, the one with fewest changes and the one with the shortest wait (9.4).

### Seat checks

Rules from DECISIONS.md R1-Q8, R2-Q3, R2-Q7, R3-Q3 and RESEARCH.md 9.6:

- **Which cards:** the top 3 cards of the first page are checked automatically (`seat_check: "auto"`); the others show "Check seats" (`"button"`); cards with no leg that can be checked now say `"none"`. When the primary provider has 50 or fewer requests left today, every card switches to the button, and the button keeps working until the budget is used up.
- **No call is made** for unreserved trains (`booking: "unreserved"`), for legs more than 60 days ahead (`"not_open_yet"`, with `booking_opens_on`), or for trains already gone (`"departed"`). The date of a leg is the day the train leaves the boarding station.
- **Each `seat` event** carries `status` (`checked`, `unreserved`, `not_open_yet`, `departed`, `not_checked` when the per-search cap of 15 calls was reached, `budget_exhausted`, `error`), the classes with their status text and kind (`available`, `rac`, `waitlist`, `regret`, `not_available`), `has_seats` for the preferred class (drives the "Has seats" tab, which the client sorts as events arrive), `provider`, `authoritative` (false for RailRadar's forecast) and `cached`.
- **Cost control:** legs are deduplicated, cached (2 h when more than a week away, 20 min within a week, 3 min for today and tomorrow), and concurrent asks for the same leg share one call. Calls run 4 at a time with 2 retries and backoff on errors. Each provider has its own budget counted per IST day (indianrailapi.com, 500) or month (RailRadar, 400 of the plan's 500, plus at most 20 a day), kept in Redis on the server.
- **Providers:** `mock` (default; deterministic sample data, every result says `provider: "mock"` and the app must label it as sample data), `indianrailapi` (primary; one class per call, so it checks the preferred class or its nearest equivalent on chair-car trains), with `railradar` as the fallback when its key is set. The indianrailapi.com request path (on `api.indianrailapi.com`) is from its API collection page and its response format is not published, so run the check below once a key is in place. RailRadar's request and answer follow [its documentation](https://railradar.in/docs/seat-availability).
- **RailRadar, used sparingly:** the free plan is 500 requests a month and every request with a valid key counts, failed ones too. So RailRadar is asked only when indianrailapi.com gives no answer (feed paused, error, no availability, or its budget spent), only from the "Check seats" button, never by automatic card checks (`RAILSAHIYOG_SEAT_FALLBACK_ON_AUTO=1` would allow it), and never retried. Its answers stay cached at least 6 hours (`RAILSAHIYOG_SEAT_FALLBACK_MIN_TTL_SECONDS`). It stops at `RAILSAHIYOG_RAILRADAR_MONTHLY_LIMIT` (400) a month and `RAILSAHIYOG_RAILRADAR_DAILY_LIMIT` (20) a day, and reads RailRadar's `X-RateLimit-Remaining-Month` header so the 100 kept back of the plan (`RAILSAHIYOG_RAILRADAR_PLAN_LIMIT` minus the monthly limit) stay unspent even though RailRadar's billing month does not start on the 1st. A monthly 429 stops it until the next month; a bad key (401/403) pauses it for an hour instead. Results say `authoritative: false` and the app labels them as a forecast. Tests and CI never call it: tests ignore `.env` and use canned answers.

#### Adding the indianrailapi.com key

1. Subscribe to the Standard plan (₹500/month) at [indianrailapi.com](https://indianrailapi.com/) and copy the API key from your dashboard.
2. Create `services/api/.env` (git ignores it; copy `.env.example`) and add:
   ```
   RAILSAHIYOG_SEAT_PROVIDER=indianrailapi
   RAILSAHIYOG_INDIANRAILAPI_KEY=<your key>
   ```
   Optionally `RAILSAHIYOG_RAILRADAR_KEY=<key>` from [railradar.in](https://railradar.in/docs) and `RAILSAHIYOG_SEAT_FALLBACK=railradar` for the fallback.
   On a small plan (for example 50 requests a day) also copy the "Small plan" lines from `.env.example`: they turn off automatic checks (button only), retries, and raise the cache lifetimes. `RAILSAHIYOG_SEAT_STORE=file` keeps the day's count in `.seat-store.json` (ignored by git) so a restart cannot overspend.
3. Make one real call (spends one request) and check the parsed result:
   `python -m railsahiyog_api.seats.check 12951 MMCT NDLS 2027-01-20 3A`
   For RailRadar add `--provider railradar`; that request counts against the same monthly and daily caps when the store is `file` or `redis`.
4. On the server, put the same lines in `deploy/.env` (see `deploy/README.md`). Never commit a key.

Settings come from `RAILSAHIYOG_*` environment variables; copy `.env.example` to `.env` for local use. Seat settings (`config.py`) include `RAILSAHIYOG_SEAT_STORE` (`memory`, `file` or `redis`), `RAILSAHIYOG_SEAT_AUTO_CARDS`, `RAILSAHIYOG_SEAT_LOW_REMAINING` and `RAILSAHIYOG_SEAT_MAX_CALLS_PER_SEARCH`. `RAILSAHIYOG_TIMETABLE_PATH` points at the build (default `../../data/build/timetable.json.gz`, which fits running from this folder). The server keeps no personal data (R2-Q5).

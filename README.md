# RailSahiyog

A connection finder for Indian Railways: it shows journeys that change between trains (Train A to station X, wait, then Train B), with up to 4 changes and a wait window you set, and then checks seat availability for each leg. It does not book tickets, track trains or handle PNRs.

The research behind it is in [RESEARCH.md](RESEARCH.md) and every agreed design choice is in [DECISIONS.md](DECISIONS.md), which wins where the two differ.

## Repository layout

| Path | What it is |
|---|---|
| `apps/web` | Mobile-first SvelteKit PWA (static build, served from a CDN) |
| `services/api` | Python FastAPI service: search API, seat-check orchestration, timetable ingest |
| `crates/search-core` | Rust trip-based search core, exposed to the API through PyO3 |
| `tests/golden` | Golden route set: real routes with hand-checked answers, run on every PR |
| `data` | Notes and small hand-made tables; raw timetable data is never committed |
| `deploy` | Docker Compose stack and notes for the Lightsail server in Mumbai |
| `.github/workflows` | CI on every pull request; deploy on every push to `main` |

## Getting started

Tools: Node 26, Python 3.14, Rust stable, Docker (for the deploy stack).

```sh
# Web app
cd apps/web && npm ci && npm run dev

# API
cd services/api && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && uvicorn railsahiyog_api.main:app --reload

# Search core
cargo test

# Golden routes
pytest tests/golden
```

Each folder has its own README with more detail.

## How work lands

1. Branch from `main` and open a pull request.
2. CI runs the web checks, API tests, Rust tests and the golden routes (`.github/workflows/ci.yml`).
3. Merging to `main` reruns CI and deploys to the server (`.github/workflows/deploy.yml`). Deploy is skipped until the server secrets are set; see `deploy/README.md`.

## Release plan

1. Direct and 1-change search, no seat checks.
2. Up to 4 changes plus seat checks.
3. Hindi, map and offline support.

## Licence

Not chosen yet; see [LICENSE](LICENSE). Timetable data sources and their terms are covered in DECISIONS.md R2-Q2.

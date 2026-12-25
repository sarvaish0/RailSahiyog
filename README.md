# RailSahiyog

A connection finder for Indian Railways: it shows journeys that change between trains (Train A to station X, wait, then Train B), with up to 4 changes and a wait window you set, and then checks seat availability for each leg. It does not book tickets, track trains or handle PNRs.

The research behind it is in [RESEARCH.md](RESEARCH.md) and every agreed design choice is in [DECISIONS.md](DECISIONS.md), which wins where the two differ.

## Repository layout

| Path | What it is |
|---|---|
| `apps/web` | Mobile-first SvelteKit PWA (static build, served from a CDN) |
| `services/api` | Python FastAPI service: search API, seat-check orchestration, timetable ingest |
| `crates/search-core` | Rust trip-based search core |
| `crates/search-py` | The search core as a Python module (PyO3, built with maturin) |
| `tests/golden` | Golden route set: real routes with hand-checked answers, run on every PR |
| `data` | Notes and small hand-made tables; raw timetable data is never committed |
| `deploy` | Docker Compose stack and notes for the Lightsail server in Mumbai |
| `.github/workflows` | CI on every pull request; deploy on every push to `main` |

## Getting started

Tools: Node 26, Python 3.14, Rust stable, Docker (for the deploy stack).

```sh
# Web app
cd apps/web && npm ci && npm run dev

# API with the search core (needs Rust), then the timetable build (data/README.md)
cd services/api && python -m venv .venv && . .venv/bin/activate
pip install ../../crates/search-py && pip install -e ".[dev]"
python -m railsahiyog_api.timetable.build --gtfs ../../data/raw/<feed>.zip
uvicorn railsahiyog_api.main:app --reload    # then try /search?from=Mumbai&to=Delhi&date=2027-01-15&max_changes=2
# Seat checks use sample (mock) data until a provider key is set: services/api/README.md

# Search core
cargo test

# Golden routes (from the repo root, with the API installed and the timetable built)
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

The code is MIT licensed; see [LICENSE](LICENSE). The timetable data and the seat provider's content are not covered by it. They keep their own terms; see [data/README.md](data/README.md) and DECISIONS.md R2-Q2. Contributions are described in [CONTRIBUTING.md](CONTRIBUTING.md).

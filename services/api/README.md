# RailSahiyog API

Python FastAPI service: journey search endpoint, seat-check orchestration (streamed with Server-Sent Events), and the timetable ingest pipeline. The search itself runs in the Rust core (`crates/search-core`), loaded as a Python module through PyO3 from stage 1. See `DECISIONS.md` R1-Q3, R2-Q3, R4-Q2.

Right now it only serves `GET /health`.

```sh
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn railsahiyog_api.main:app --reload      # http://localhost:8000/docs
pytest
ruff check . && ruff format --check .
mypy
```

Settings come from `RAILSAHIYOG_*` environment variables; copy `.env.example` to `.env` for local use. The server keeps no personal data (R2-Q5).

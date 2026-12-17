# Data

Timetable ingest works on a layered merge of sources (DECISIONS.md R2-Q2, R2-Q8): GTFS feed facts (development only until its licence is cleared), datameet stations (CC0), the data.gov.in 2015 timetable as a cross-check (GODL), and a manual update table. Builds are versioned and refreshed weekly. Stage 1 uses the GTFS feed only.

Raw downloads and built timetables are **not committed** (see `.gitignore`): the GTFS feed has no licence, so the repo must not republish it. Only small hand-made tables are committed here, each row with its source.

## Building the timetable

1. Download the feed the golden routes were checked against into `data/raw/` (about 4 MB):
   `https://files.mobilitydatabase.org/mdb-2867/mdb-2867-202608310026/mdb-2867-202608310026.zip`
   (SHA-256 `a0347d046ccc66b182f08df88dd5eb6153fd19610a58c87d14e1e6910c937be8`, feed_version 2026-08-30-02-22-43). The newest copy is always at `https://files.mobilitydatabase.org/mdb-2867/latest.zip`.
2. With the API installed (see `services/api/README.md`), from the repo root:

   ```sh
   python -m railsahiyog_api.timetable.build --gtfs data/raw/mdb-2867-202608310026.zip
   ```

   This writes `data/build/timetable.json.gz` and prints what it kept and dropped. On the pinned feed: 7,641 trains and 8,227 stations kept; 12 freight and parcel services and 2,940 suburban locals dropped; 1 train with no running days dropped; 202 trains whose service is missing from `calendar.txt` get their running days from the service name (for example `Mon-Wed-Fri_20260329-20270830`).

## Tables

| File | What it holds |
|---|---|
| `cities.csv` | Stations of each multi-station city, and names people type for it ("Bombay"). Searching a city searches all its stations (R3-Q1). |
| `transfers.csv` | Hand-checked minutes to change between two stations of the same city (R4-Q3). Empty so far: every same-city pair uses the 90 min default, and the API marks those changes `transfer_checked: false`. |
| `train_overrides.csv` | Category fixes for trains the name rules get wrong. A category of `freight` or `suburban` drops the train. |

Train categories come from the train name and number (`services/api/src/railsahiyog_api/timetable/categories.py`), because the feed has no category field.

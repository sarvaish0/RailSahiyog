# Search core (Rust)

Trip-based connection search (RESEARCH.md section 9), plain Rust with no dependencies.

- `timetable.rs`: stations, trains with their running days (date range and weekdays), and a per-station list of departures sorted by time of day. Trains that run over several days are handled by keeping every stop time as an offset from the day the train started.
- `search.rs`: the search. State is "on train run R from stop i", so the max-wait rule stays correct (9.1). A departure window is a range search, latest departure first. Branches that can only end longer than twice the fastest journey found so far are cut during the search (target pruning, 9.3); this never changes the answer, since those journeys are dropped afterwards anyway. Results go through the agreed duration caps (R3-Q5), a Pareto filter on departure, arrival and changes, one card per train sequence with the recommended change station and alternatives (9.4), and the sort orders of R1-Q10 with the R3-Q4 penalties. All tuning values are in `SearchOptions`.
- `scenario_tests.rs`: hand-made networks covering the max-wait trap, midnight, multi-day and weekday-only trains, cross-station changes, departure windows, alternatives, and four changes across three midnights.

The engine and, from stage 2, the API allow up to 4 changes. On the real timetable a 4-change search with a 24 h wait takes about 10 to 350 ms; 1-change searches take 1 to 5 ms. The Python module lives in `crates/search-py`.

```sh
cargo test -p railsahiyog-search-core
cargo clippy --workspace --all-targets -- -D warnings
cargo fmt --check
```

Correctness on the real timetable is checked by `tests/golden`, including comparisons with brute-force searches (`tests/golden/oracle.py`) for one change and for two to four.

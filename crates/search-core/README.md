# Search core (Rust)

Trip-based connection search with weekday caching (RESEARCH.md section 9), range search over a departure window (R1-Q6), Pareto filtering and the max-wait rule. It will be exposed to the API as a Python module with PyO3 and built with maturin, so it ships inside the API service (R1-Q3).

```sh
cargo test -p railsahiyog-search-core
cargo clippy --all-targets -- -D warnings
cargo fmt --check
```

R2-Q1 allows a Python/Numba prototype first if no one owns the Rust code yet; if so, the prototype lives in `services/api` and must pass the same golden routes.

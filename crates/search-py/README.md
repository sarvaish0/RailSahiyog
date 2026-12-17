# Search core for Python (PyO3)

Builds the `railsahiyog_search` Python module from `crates/search-core` with [maturin](https://www.maturin.rs/). The API (`services/api`) loads the timetable build into `railsahiyog_search.Timetable` once and calls `search()` per request; the search releases the GIL. Types are in `railsahiyog_search.pyi`.

Needs a Rust toolchain and Python 3.13 or newer (the wheel uses the stable ABI, `abi3-py313`).

```sh
pip install ./crates/search-py                 # build and install
# or, while working on the Rust code (from an activated venv):
pip install maturin && maturin develop --release -m crates/search-py/Cargo.toml
```

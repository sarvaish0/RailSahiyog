# Build from the repository root, since the image needs the Rust search core:
#   docker build -f services/api/Dockerfile .

# 1. Build the search core into a Python wheel (PyO3, maturin).
# The full python image already has curl and a C toolchain.
FROM python:3.14 AS search-core
ENV PIP_NO_CACHE_DIR=1 PATH=/root/.cargo/bin:$PATH
RUN curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable \
    && pip install "maturin>=1.16,<2"
WORKDIR /src
COPY Cargo.toml Cargo.lock rustfmt.toml ./
COPY crates ./crates
RUN maturin build --release --manifest-path crates/search-py/Cargo.toml --out /wheels

# 2. The API, with the search core wheel and the small data tables.
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RAILSAHIYOG_TIMETABLE_PATH=/app/data/build/timetable.json.gz

WORKDIR /app
COPY --from=search-core /wheels /wheels
RUN pip install /wheels/*.whl && rm -rf /wheels
COPY services/api/pyproject.toml services/api/README.md ./
COPY services/api/src ./src
RUN pip install .
COPY data/cities.csv data/transfers.csv data/train_overrides.csv ./data/

RUN useradd --create-home --uid 10001 app && mkdir -p data/build data/raw && chown app data/build
USER app

EXPOSE 8000
CMD ["uvicorn", "railsahiyog_api.main:app", "--host", "0.0.0.0", "--port", "8000"]

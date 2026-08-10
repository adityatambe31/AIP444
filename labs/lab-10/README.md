# Lab 10: Media Data URI Library (Python)

A small utility library for encoding/decoding media files
(images, audio, video) as Base64 Data URIs.

## Setup

```bash
pip install -e ".[dev]"
```

Then download test fixtures:

```bash
cd tests/fixtures
./download_fixtures.sh
cd ../..
```

## Run tests

```bash
pytest -v
```

## Usage (once implemented)

```bash
python -m src.cli tests/fixtures/test.png
```

## Structure

- `src/` — library source (`types.py`, `encode.py`, `decode.py`, `cli.py`)
- `tests/` — test suite + `tests/fixtures/` sample media
- `AGENTS.md` — context file for Codex CLI

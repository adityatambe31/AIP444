# AGENTS.md

## Project

A utility library for encoding and decoding media files
as Base64 Data URIs. Supports common image, audio, and
video formats (PNG, JPEG, GIF, WEBP, SVG, MP3, WAV, OGG,
MP4, WEBM).

## Tech Stack

- Python 3.10+ with type hints
- Pydantic for validation
- pytest for testing

## Structure

- `src/` — Library source code
- `tests/` — Test files
- `tests/fixtures/` — Small sample media files for testing

## Commands

- `pytest` — Run all tests
- `pytest -v` — Run tests with verbose output

## Conventions

- All public functions must have docstrings (Args/Returns/Raises)
- All exported types must use Pydantic models
- Handle errors explicitly — never silently swallow failures
- Run tests before considering any task complete
- Keep functions small and focused — one job per function
- SVG is text-based, not binary — handle it distinctly from
  other (binary) formats when reading/writing files

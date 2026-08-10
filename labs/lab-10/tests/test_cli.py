from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from src.encode import encode_file


REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).parent / "fixtures"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "src.cli", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.asyncio
async def test_cli_prints_data_uri_for_supported_file() -> None:
    fixture_path = FIXTURES_DIR / "test.png"
    expected = await encode_file(fixture_path)

    result = run_cli(str(fixture_path))

    assert result.returncode == 0
    assert result.stdout.strip() == expected.raw
    assert result.stderr == ""


def test_cli_without_args_prints_usage_to_stderr() -> None:
    result = run_cli()

    assert result.returncode == 1
    assert result.stdout == ""
    assert "usage" in result.stderr.lower()


def test_cli_help_prints_usage_to_stderr() -> None:
    result = run_cli("--help")

    assert result.returncode == 1
    assert result.stdout == ""
    assert "usage" in result.stderr.lower()


def test_cli_missing_file_prints_error_to_stderr() -> None:
    missing_path = FIXTURES_DIR / "does-not-exist.png"

    result = run_cli(str(missing_path))

    assert result.returncode == 1
    assert result.stdout == ""
    assert (
        "does not exist" in result.stderr.lower()
        or "not found" in result.stderr.lower()
    )


def test_cli_unsupported_extension_prints_error_to_stderr(
    tmp_path: Path,
) -> None:
    unsupported_file = tmp_path / "image.bmp"
    unsupported_file.write_bytes(b"not-a-supported-format")

    result = run_cli(str(unsupported_file))

    assert result.returncode == 1
    assert result.stdout == ""
    assert "unsupported" in result.stderr.lower()

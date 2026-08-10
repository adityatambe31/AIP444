from __future__ import annotations

import base64
from pathlib import Path

import pytest

from src.encode import encode_file
from src.decode import decode_to_bytes
from src.types import EXTENSION_TO_MIME, get_category


FIXTURES_DIR = Path(__file__).parent / "fixtures"
SUPPORTED_FIXTURES = [
    "test.png",
    "test.jpg",
    "test.gif",
    "test.webp",
    "test.svg",
    "test.mp4",
    "test.webm",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("fixture_name", SUPPORTED_FIXTURES)
async def test_encode_file_builds_expected_data_uri_prefix(
    fixture_name: str,
) -> None:
    fixture_path = FIXTURES_DIR / fixture_name
    extension = fixture_path.suffix.lstrip(".")
    expected_media_type = EXTENSION_TO_MIME[extension]

    result = await encode_file(fixture_path)

    assert result.media_type == expected_media_type
    assert result.category == get_category(expected_media_type)
    assert result.base64
    assert result.raw.startswith(
        f"data:{expected_media_type.value};base64,"
    )
    assert result.raw == (
        f"data:{expected_media_type.value};base64,{result.base64}"
    )


@pytest.mark.asyncio
async def test_encode_file_handles_svg_as_text() -> None:
    fixture_path = FIXTURES_DIR / "test.svg"
    svg_text = fixture_path.read_text(encoding="utf-8")
    expected_base64 = base64.b64encode(
        svg_text.encode("utf-8")
    ).decode("ascii")

    result = await encode_file(fixture_path)

    assert result.media_type == EXTENSION_TO_MIME["svg"]
    assert result.base64 == expected_base64
    assert decode_to_bytes(result.raw) == svg_text.encode("utf-8")


@pytest.mark.asyncio
async def test_encode_file_raises_for_missing_file() -> None:
    missing_path = FIXTURES_DIR / "does-not-exist.png"

    with pytest.raises(FileNotFoundError):
        await encode_file(missing_path)


@pytest.mark.asyncio
async def test_encode_file_raises_for_unsupported_extension(
    tmp_path: Path,
) -> None:
    unsupported_file = tmp_path / "image.bmp"
    unsupported_file.write_bytes(b"not-a-supported-format")

    with pytest.raises(ValueError):
        await encode_file(unsupported_file)


@pytest.mark.asyncio
async def test_encode_file_raises_for_empty_supported_file(
    tmp_path: Path,
) -> None:
    empty_file = tmp_path / "empty.png"
    empty_file.write_bytes(b"")

    with pytest.raises(ValueError):
        await encode_file(empty_file)

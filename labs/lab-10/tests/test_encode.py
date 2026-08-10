from __future__ import annotations

import base64
from pathlib import Path

import pytest

from src.decode import decode_to_bytes, decode_to_file
from src.encode import encode_bytes, encode_file
from src.types import (
    EXTENSION_TO_MIME,
    MediaType,
    get_category,
)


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


def test_encode_bytes_builds_expected_data_uri() -> None:
    data = b"\x89PNG\r\n\x1a\nbinary\x00payload"

    result = encode_bytes(data, "image/png")

    expected_base64 = base64.b64encode(data).decode("ascii")
    assert result.media_type == MediaType.PNG
    assert result.category == get_category(MediaType.PNG)
    assert result.base64 == expected_base64
    assert (
        result.raw
        == f"data:{MediaType.PNG.value};base64,{expected_base64}"
    )


def test_encode_bytes_supports_svg_bytes() -> None:
    svg_bytes = (
        b"<svg xmlns=\"http://www.w3.org/2000/svg\">\n"
        b"<text>hello</text>\n"
        b"</svg>\n"
    )

    result = encode_bytes(svg_bytes, "image/svg+xml")

    expected_base64 = base64.b64encode(svg_bytes).decode("ascii")
    assert result.media_type == MediaType.SVG
    assert result.category == get_category(MediaType.SVG)
    assert result.base64 == expected_base64
    assert decode_to_bytes(result.raw) == svg_bytes


def test_encode_bytes_raises_for_unsupported_mime_type() -> None:
    with pytest.raises(ValueError):
        encode_bytes(b"hello", "image/bmp")


def test_encode_bytes_raises_for_empty_bytes() -> None:
    with pytest.raises(ValueError):
        encode_bytes(b"", "image/png")


@pytest.mark.asyncio
async def test_svg_round_trip_preserves_exact_crlf_bytes(
    tmp_path: Path,
) -> None:
    original_bytes = (
        b"<svg xmlns=\"http://www.w3.org/2000/svg\">\r\n"
        b"<text>Hello</text>\r\n"
        b"</svg>\r\n"
    )
    source_path = tmp_path / "crlf.svg"
    output_path = tmp_path / "decoded.svg"
    source_path.write_bytes(original_bytes)

    encoded = await encode_file(source_path)
    await decode_to_file(encoded.raw, output_path)

    assert decode_to_bytes(encoded.raw) == original_bytes
    assert output_path.read_bytes() == original_bytes


@pytest.mark.asyncio
async def test_encode_file_matches_extensions_case_insensitively(
    tmp_path: Path,
) -> None:
    file_bytes = b"\x89PNG\r\n\x1a\nsame-bytes"
    lower_path = tmp_path / "sample.png"
    upper_path = tmp_path / "sample.PNG"
    lower_path.write_bytes(file_bytes)
    upper_path.write_bytes(file_bytes)

    lower_result = await encode_file(lower_path)
    upper_result = await encode_file(upper_path)

    assert upper_result.media_type == MediaType.PNG
    assert upper_result.category == get_category(MediaType.PNG)
    assert upper_result.base64 == lower_result.base64
    assert upper_result.raw == lower_result.raw

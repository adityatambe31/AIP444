from __future__ import annotations

import base64
from pathlib import Path

import pytest

from src.decode import (
    decode_to_bytes,
    decode_to_file,
    parse_data_uri,
)
from src.encode import encode_file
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


def build_data_uri(fixture_name: str) -> tuple[str, str]:
    fixture_path = FIXTURES_DIR / fixture_name
    extension = fixture_path.suffix.lstrip(".")
    media_type = EXTENSION_TO_MIME[extension]
    raw_bytes = fixture_path.read_bytes()
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    uri = f"data:{media_type.value};base64,{encoded}"
    return uri, encoded


@pytest.mark.parametrize("fixture_name", SUPPORTED_FIXTURES)
def test_parse_data_uri_extracts_components(
    fixture_name: str,
) -> None:
    fixture_path = FIXTURES_DIR / fixture_name
    extension = fixture_path.suffix.lstrip(".")
    expected_media_type = EXTENSION_TO_MIME[extension]
    uri, encoded = build_data_uri(fixture_name)

    result = parse_data_uri(uri)

    assert result.media_type == expected_media_type
    assert result.category == get_category(expected_media_type)
    assert result.base64 == encoded
    assert result.raw == uri


@pytest.mark.asyncio
@pytest.mark.parametrize("fixture_name", SUPPORTED_FIXTURES)
async def test_encode_then_decode_round_trip_returns_original_bytes(
    fixture_name: str,
) -> None:
    fixture_path = FIXTURES_DIR / fixture_name
    original_bytes = fixture_path.read_bytes()

    encoded = await encode_file(fixture_path)

    assert decode_to_bytes(encoded.raw) == original_bytes


def test_parse_data_uri_raises_without_data_prefix() -> None:
    uri = "image/png;base64,Zm9v"

    with pytest.raises(ValueError):
        parse_data_uri(uri)


def test_parse_data_uri_raises_without_base64_separator() -> None:
    uri = "data:image/png,Zm9v"

    with pytest.raises(ValueError):
        parse_data_uri(uri)


def test_parse_data_uri_raises_for_unsupported_mime_type() -> None:
    encoded = base64.b64encode(b"hello").decode("ascii")
    uri = f"data:image/bmp;base64,{encoded}"

    with pytest.raises(ValueError):
        parse_data_uri(uri)


def test_parse_data_uri_raises_for_invalid_base64_content() -> None:
    uri = "data:image/png;base64,###not-valid-base64###"

    with pytest.raises(ValueError):
        parse_data_uri(uri)


@pytest.mark.asyncio
async def test_decode_to_file_writes_binary_bytes_exactly(
    tmp_path: Path,
) -> None:
    payload = b"\x89PNG\r\n\x1a\nbinary\x00payload"
    encoded = base64.b64encode(payload).decode("ascii")
    uri = f"data:image/png;base64,{encoded}"
    output_path = tmp_path / "nested" / "image.png"

    await decode_to_file(uri, output_path)

    assert output_path.exists()
    assert output_path.read_bytes() == payload


@pytest.mark.asyncio
async def test_decode_to_file_writes_svg_bytes_exactly(
    tmp_path: Path,
) -> None:
    svg_bytes = (
        b"<svg xmlns=\"http://www.w3.org/2000/svg\">\n"
        b"<text>hello</text>\n"
        b"</svg>\n"
    )
    encoded = base64.b64encode(svg_bytes).decode("ascii")
    uri = f"data:image/svg+xml;base64,{encoded}"
    output_path = tmp_path / "svg" / "image.svg"

    await decode_to_file(uri, output_path)

    assert output_path.exists()
    assert output_path.read_bytes() == svg_bytes


@pytest.mark.asyncio
async def test_decode_to_file_creates_parent_directories(
    tmp_path: Path,
) -> None:
    payload = b"webm-bytes"
    encoded = base64.b64encode(payload).decode("ascii")
    uri = f"data:video/webm;base64,{encoded}"
    output_path = tmp_path / "deep" / "nested" / "video.webm"

    await decode_to_file(uri, output_path)

    assert output_path.parent.is_dir()
    assert output_path.read_bytes() == payload


@pytest.mark.asyncio
async def test_decode_to_file_raises_for_invalid_svg_utf8_content(
    tmp_path: Path,
) -> None:
    invalid_svg_bytes = b"\xff\xfe\xfa"
    encoded = base64.b64encode(invalid_svg_bytes).decode("ascii")
    uri = f"data:image/svg+xml;base64,{encoded}"
    output_path = tmp_path / "invalid.svg"

    with pytest.raises(ValueError, match="Invalid UTF-8 SVG content"):
        await decode_to_file(uri, output_path)

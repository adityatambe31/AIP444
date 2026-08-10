# src/encode.py
import base64
from pathlib import Path

from .types import (
    EXTENSION_TO_MIME,
    DataURI,
    MediaType,
    get_category,
)


def _build_data_uri(
    data: bytes, media_type: MediaType
) -> DataURI:
    encoded = base64.b64encode(data).decode("ascii")
    raw = f"data:{media_type.value};base64,{encoded}"
    return DataURI(
        media_type=media_type,
        category=get_category(media_type),
        base64=encoded,
        raw=raw,
    )


def _resolve_media_type(
    file_path: Path,
) -> MediaType:
    extension = file_path.suffix.lower().lstrip(".")
    try:
        return EXTENSION_TO_MIME[extension]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported file extension: {file_path.suffix}"
        ) from exc


async def encode_file(file_path: str | Path) -> DataURI:
    """
    Read a media file from disk and return it as a
    Data URI.

    Args:
        file_path: Path to the media file

    Returns:
        A DataURI object with the encoded content

    Raises:
        FileNotFoundError: If the file doesn't exist
        ValueError: If the file extension is unsupported
        ValueError: If the file is empty (0 bytes)
        ValueError: If an SVG file is not valid UTF-8
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(
            f"File does not exist: {path}"
        )

    media_type = _resolve_media_type(path)

    if media_type == MediaType.SVG:
        data = path.read_bytes()
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                "Invalid UTF-8 SVG content"
            ) from exc
    else:
        data = path.read_bytes()

    if not data:
        raise ValueError("File is empty")

    return _build_data_uri(data, media_type)


def encode_bytes(
    data: bytes, mime_type: str
) -> DataURI:
    """
    Encode raw bytes as a Data URI with the given
    MIME type.

    Args:
        data: The raw binary data
        mime_type: A valid MIME type string

    Returns:
        A DataURI object

    Raises:
        ValueError: If the MIME type is unsupported
        ValueError: If the data is empty
    """
    if not data:
        raise ValueError("Data must not be empty")

    try:
        media_type = MediaType(mime_type)
    except ValueError as exc:
        raise ValueError(
            f"Unsupported MIME type: {mime_type}"
        ) from exc

    return _build_data_uri(data, media_type)

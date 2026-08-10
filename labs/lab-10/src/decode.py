# src/decode.py
import base64
import binascii
from pathlib import Path

from .types import DataURI, MediaType, get_category


def _decode_base64(encoded: str) -> bytes:
    try:
        return base64.b64decode(encoded, validate=True)
    except binascii.Error as exc:
        raise ValueError(
            "Invalid Base64 content"
        ) from exc


def parse_data_uri(uri: str) -> DataURI:
    """
    Parse a Data URI string into its components.

    Args:
        uri: A complete Data URI string
            (e.g. "data:image/png;base64,iVBOR...")

    Returns:
        A DataURI object with parsed components

    Raises:
        ValueError: If the string is not a valid Data URI
        ValueError: If the MIME type is unsupported
        ValueError: If the Base64 content is invalid
    """
    if not uri.startswith("data:"):
        raise ValueError(
            "Data URI must start with 'data:'"
        )

    header, separator, encoded = uri.partition(";base64,")
    if not separator:
        raise ValueError(
            "Data URI must include ';base64,'"
        )

    mime_type = header.removeprefix("data:")
    try:
        media_type = MediaType(mime_type)
    except ValueError as exc:
        raise ValueError(
            f"Unsupported MIME type: {mime_type}"
        ) from exc

    _decode_base64(encoded)

    return DataURI(
        media_type=media_type,
        category=get_category(media_type),
        base64=encoded,
        raw=uri,
    )


def decode_to_bytes(uri: str) -> bytes:
    """
    Decode a Data URI string back into raw binary data.

    Args:
        uri: A complete Data URI string

    Returns:
        The decoded binary data

    Raises:
        ValueError: If the URI is invalid
    """
    parsed = parse_data_uri(uri)
    return _decode_base64(parsed.base64)


async def decode_to_file(
    uri: str, output_path: str | Path
) -> None:
    """
    Decode a Data URI and write the result to a file.

    Args:
        uri: A complete Data URI string
        output_path: Where to write the decoded file

    Raises:
        ValueError: If the URI is invalid
    """
    parsed = parse_data_uri(uri)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    data = _decode_base64(parsed.base64)
    if parsed.media_type == MediaType.SVG:
        try:
            output.write_text(
                data.decode("utf-8"),
                encoding="utf-8",
            )
        except UnicodeDecodeError as exc:
            raise ValueError(
                "Invalid UTF-8 SVG content"
            ) from exc
        return

    output.write_bytes(data)

# src/__init__.py — Public API
from .encode import encode_file, encode_bytes
from .decode import (
    parse_data_uri,
    decode_to_bytes,
    decode_to_file,
)
from .types import (
    MediaType,
    MediaCategory,
    DataURI,
    EXTENSION_TO_MIME,
    get_category,
)

__all__ = [
    "encode_file",
    "encode_bytes",
    "parse_data_uri",
    "decode_to_bytes",
    "decode_to_file",
    "MediaType",
    "MediaCategory",
    "DataURI",
    "EXTENSION_TO_MIME",
    "get_category",
]

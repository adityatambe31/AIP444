from __future__ import annotations

import asyncio
import sys

from . import encode_file


USAGE = "Usage: python -m src.cli <file-path>"


def _print_usage() -> None:
    sys.stderr.write(f"{USAGE}\n")


async def _encode_from_argv(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] == "--help":
        _print_usage()
        return 1

    file_path = argv[1]

    try:
        result = await encode_file(file_path)
    except FileNotFoundError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1
    except ValueError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1

    sys.stdout.write(f"{result.raw}\n")
    return 0


def main() -> int:
    """
    Encode a media file path from ``sys.argv`` as a Data URI.

    Returns:
        Process exit code: ``0`` on success, ``1`` on usage or
        encoding errors.
    """
    return asyncio.run(_encode_from_argv(sys.argv))


if __name__ == "__main__":
    raise SystemExit(main())

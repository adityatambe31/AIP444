"""
Verbose/debug logging to stderr.

Requirement: normal program output (reports, JSON, status messages) goes to
stdout. Diagnostic/debug information goes to stderr, and is only emitted when
--verbose/--debug is passed or LOG_LEVEL=debug is set. This keeps stdout
pipeable/clean while still giving a full trace when you need one (e.g. for
the demo video).
"""

from __future__ import annotations

import sys
import time

_VERBOSE = False


def set_verbose(value: bool) -> None:
    global _VERBOSE
    _VERBOSE = value


def is_verbose() -> bool:
    return _VERBOSE


def debug(msg: str) -> None:
    if _VERBOSE:
        ts = time.strftime("%H:%M:%S")
        print(f"[DEBUG {ts}] {msg}", file=sys.stderr)


def info(msg: str) -> None:
    # Status messages a user would want to see even without --verbose,
    # but that still don't belong on stdout (which is reserved for report/
    # data output when this is used as a pipeable CLI).
    print(f"[INFO] {msg}", file=sys.stderr)


def warn(msg: str) -> None:
    print(f"[WARN] {msg}", file=sys.stderr)


def error(msg: str) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)

"""
PDF utilities: extract text, and estimate a "capture date" (when the PDF was
saved) so relative dates in postings ("Posted 3 days ago") can be resolved
against something other than "right now".
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pdfplumber

from src import logging_utils as log


class PDFExtractionError(RuntimeError):
    pass


def extract_text(pdf_path: str | Path) -> str:
    """Extract all text from a PDF. Raises PDFExtractionError on failure."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise PDFExtractionError(f"File not found: {pdf_path}")

    try:
        chunks: list[str] = []
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                chunks.append(text)
                log.debug(f"Extracted page {i + 1}/{len(pdf.pages)} of {pdf_path.name} "
                           f"({len(text)} chars)")
        full_text = "\n".join(chunks).strip()
        if not full_text:
            raise PDFExtractionError(
                f"No extractable text in {pdf_path.name} (it may be a scanned image PDF)."
            )
        return full_text
    except PDFExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - we deliberately wrap all pdfplumber failures
        raise PDFExtractionError(f"Failed to parse {pdf_path.name}: {exc}") from exc


def estimate_capture_date(pdf_path: str | Path) -> tuple[dt.date, str]:
    """
    Best-effort guess at when the PDF was captured/saved, used to resolve
    relative dates like "Posted 3 days ago" in the posting text.

    Falls back to the file's modification time, and if that's unavailable,
    to today's date (with a note explaining the approximation, per the
    assignment's guidance to note this limitation).
    """
    pdf_path = Path(pdf_path)
    try:
        mtime = os.path.getmtime(pdf_path)
        capture_date = dt.datetime.fromtimestamp(mtime).date()
        return capture_date, "capture date estimated from file modification time"
    except OSError as exc:
        log.warn(f"Could not read mtime for {pdf_path.name}: {exc}. Using today's date.")
        return dt.date.today(), "capture date unknown, used extraction date as approximation"

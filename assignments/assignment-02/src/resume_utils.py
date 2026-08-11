"""
Resume text extraction. Supports .pdf and .docx (the two formats resumes
actually show up in). Reuses pdfplumber for PDFs (same as pdf_utils.py) and
python-docx for Word files.
"""

from __future__ import annotations

from pathlib import Path

import pdfplumber
from docx import Document

from src import logging_utils as log


class ResumeExtractionError(RuntimeError):
    pass


def _extract_pdf_text(path: Path) -> str:
    chunks: list[str] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            chunks.append(text)
            log.debug(f"Resume PDF page {i + 1}/{len(pdf.pages)} ({len(text)} chars)")
    return "\n".join(chunks).strip()


def _extract_docx_text(path: Path) -> str:
    doc = Document(str(path))
    parts: list[str] = []

    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())

    # Resumes sometimes use tables for layout (e.g. skills grids, date columns).
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    return "\n".join(parts).strip()


def extract_resume_text(resume_path: str | Path) -> str:
    """Extract plain text from a resume file. Raises ResumeExtractionError on failure."""
    resume_path = Path(resume_path)
    if not resume_path.exists():
        raise ResumeExtractionError(f"File not found: {resume_path}")

    suffix = resume_path.suffix.lower()
    try:
        if suffix == ".pdf":
            text = _extract_pdf_text(resume_path)
        elif suffix in (".docx", ".doc"):
            if suffix == ".doc":
                raise ResumeExtractionError(
                    "Legacy .doc is not supported — save/export the resume as .docx or .pdf."
                )
            text = _extract_docx_text(resume_path)
        else:
            raise ResumeExtractionError(
                f"Unsupported resume file type '{suffix}'. Use .pdf or .docx."
            )
    except ResumeExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - wrap all parser-library failures
        raise ResumeExtractionError(f"Failed to parse {resume_path.name}: {exc}") from exc

    if not text:
        raise ResumeExtractionError(
            f"No extractable text in {resume_path.name} (it may be a scanned image PDF)."
        )
    return text

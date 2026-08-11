"""
Phase 1: Job Market Analysis — CLI entry point.

Usage:
    python -m src.phase1_market --postings-dir postings/ [--verbose]

Reads all PDFs in --postings-dir, extracts structured data for any that
haven't been processed yet (skip logic via a content-hash manifest so
re-running is cheap), researches each company via web search, aggregates
everything into a market analysis, and writes:
    data/jobs/<slug>.json            (one per posting)
    data/analysis/market-analysis.json
    reports/market-analysis.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src import logging_utils as log
from src.company_research import research_company
from src.config import ConfigError, get_client, load_settings
from src.extract_job import extract_job_posting
from src.market_report import build_market_analysis, render_market_report_md
from src.pdf_utils import PDFExtractionError
from src.schemas import JobPosting
from src.utils import Manifest, file_hash, slugify

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_JOBS_DIR = PROJECT_ROOT / "data" / "jobs"
DATA_ANALYSIS_DIR = PROJECT_ROOT / "data" / "analysis"
REPORTS_DIR = PROJECT_ROOT / "reports"
MANIFEST_PATH = DATA_JOBS_DIR / "_manifest.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Phase 1: Job Market Analysis")
    parser.add_argument(
        "--postings-dir",
        default=str(PROJECT_ROOT / "postings"),
        help="Directory containing job posting PDFs (default: ./postings)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-process all postings even if already extracted.",
    )
    parser.add_argument("--verbose", "--debug", dest="verbose", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    log.set_verbose(args.verbose)

    try:
        settings = load_settings()
    except ConfigError as exc:
        log.error(str(exc))
        sys.exit(1)

    client = get_client(settings)

    postings_dir = Path(args.postings_dir)
    if not postings_dir.exists():
        log.error(
            f"Postings directory not found: {postings_dir}. "
            "Create it and add at least 8 job posting PDFs (see README)."
        )
        sys.exit(1)

    pdf_files = sorted(postings_dir.glob("*.pdf"))
    if not pdf_files:
        log.error(f"No PDF files found in {postings_dir}.")
        sys.exit(1)

    DATA_JOBS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = Manifest(MANIFEST_PATH)
    all_postings: list[JobPosting] = []
    processed, skipped, failed = 0, 0, 0

    for pdf_path in pdf_files:
        content_hash = file_hash(pdf_path)
        existing_slug = manifest.already_processed(pdf_path.name, content_hash)

        if existing_slug and not args.force:
            existing_json = DATA_JOBS_DIR / f"{existing_slug}.json"
            if existing_json.exists():
                log.info(f"Skipping {pdf_path.name} (already processed -> {existing_json.name})")
                all_postings.append(JobPosting.model_validate_json(existing_json.read_text()))
                skipped += 1
                continue

        log.info(f"Processing {pdf_path.name} ...")
        try:
            posting = extract_job_posting(client, settings.extraction_model, str(pdf_path))
        except PDFExtractionError as exc:
            log.error(f"Skipping {pdf_path.name}: {exc}")
            failed += 1
            continue
        except Exception as exc:  # noqa: BLE001 - never let one bad posting crash the run
            log.error(f"Extraction failed for {pdf_path.name}: {exc}")
            failed += 1
            continue

        try:
            posting.company_research = research_company(
                client,
                settings.reasoning_model,
                settings.tavily_api_key,
                posting.company_name,
                posting.job_title,
            )
        except Exception as exc:  # noqa: BLE001 - graceful degradation, per spec
            log.warn(f"Company research failed for {posting.company_name}: {exc}")
            posting.company_research.research_failed = True

        slug = slugify(f"{posting.job_title}-{posting.company_name}")
        base_slug, n = slug, 2
        while (DATA_JOBS_DIR / f"{slug}.json").exists() and slug != existing_slug:
            slug = f"{base_slug}-{n}"
            n += 1

        out_path = DATA_JOBS_DIR / f"{slug}.json"
        out_path.write_text(posting.model_dump_json(indent=2))
        manifest.record(pdf_path.name, content_hash, slug)
        manifest.save()

        all_postings.append(posting)
        processed += 1
        log.info(f"  -> saved {out_path.relative_to(PROJECT_ROOT)}")

    if not all_postings:
        log.error("No postings were successfully processed or loaded. Aborting.")
        sys.exit(1)

    log.info(
        f"Done extracting: {processed} processed, {skipped} skipped, {failed} failed "
        f"(total available: {len(all_postings)})"
    )

    log.info("Building market analysis...")
    try:
        analysis = build_market_analysis(client, settings.reasoning_model, all_postings)
    except Exception as exc:  # noqa: BLE001
        log.error(f"Market analysis generation failed: {exc}")
        sys.exit(1)

    analysis_json_path = DATA_ANALYSIS_DIR / "market-analysis.json"
    analysis_json_path.write_text(analysis.model_dump_json(indent=2))

    report_md = render_market_report_md(analysis, all_postings)
    report_path = REPORTS_DIR / "market-analysis.md"
    report_path.write_text(report_md)

    log.info(f"Wrote {analysis_json_path.relative_to(PROJECT_ROOT)}")
    log.info(f"Wrote {report_path.relative_to(PROJECT_ROOT)}")
    print(f"Market analysis complete: {len(all_postings)} postings analyzed.")
    print(f"Report: {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

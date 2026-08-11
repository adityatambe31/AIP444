"""
Phase 2: Resume Gap Analysis — CLI entry point.

Usage:
    python -m src.phase2_gap_analysis --resume path/to/resume.pdf [--verbose]

Requires Phase 1 to have already run (reads data/analysis/market-analysis.json).
Extracts a structured profile from the resume (skip-if-unchanged via the same
content-hash manifest pattern as Phase 1), diffs it against the market
analysis, and writes:
    data/resume/<slug>.json              (structured resume extraction)
    data/analysis/gap-analysis.json
    reports/gap-analysis.md
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import logging_utils as log
from src.config import ConfigError, get_client, load_settings
from src.extract_resume import extract_resume_profile
from src.gap_analysis import build_gap_analysis, render_gap_report_md
from src.resume_utils import ResumeExtractionError
from src.schemas import MarketAnalysis, ResumeProfile
from src.utils import Manifest, file_hash, slugify

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RESUME_DIR = PROJECT_ROOT / "data" / "resume"
DATA_ANALYSIS_DIR = PROJECT_ROOT / "data" / "analysis"
REPORTS_DIR = PROJECT_ROOT / "reports"
MANIFEST_PATH = DATA_RESUME_DIR / "_manifest.json"
MARKET_ANALYSIS_PATH = DATA_ANALYSIS_DIR / "market-analysis.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Phase 2: Resume Gap Analysis")
    parser.add_argument(
        "--resume",
        required=True,
        help="Path to a resume file (.pdf or .docx).",
    )
    parser.add_argument(
        "--market-analysis",
        default=str(MARKET_ANALYSIS_PATH),
        help=f"Path to Phase 1's market-analysis.json (default: {MARKET_ANALYSIS_PATH.relative_to(PROJECT_ROOT)})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-extract the resume even if already processed.",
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

    resume_path = Path(args.resume)
    if not resume_path.exists():
        log.error(f"Resume file not found: {resume_path}")
        sys.exit(1)

    market_path = Path(args.market_analysis)
    if not market_path.exists():
        log.error(
            f"Market analysis not found at {market_path}. Run Phase 1 first: "
            "python -m src.phase1_market --postings-dir postings/"
        )
        sys.exit(1)
    market = MarketAnalysis.model_validate_json(market_path.read_text())

    DATA_RESUME_DIR.mkdir(parents=True, exist_ok=True)
    DATA_ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = Manifest(MANIFEST_PATH)
    content_hash = file_hash(resume_path)
    existing_slug = manifest.already_processed(resume_path.name, content_hash)

    resume_profile: ResumeProfile | None = None
    if existing_slug and not args.force:
        existing_json = DATA_RESUME_DIR / f"{existing_slug}.json"
        if existing_json.exists():
            log.info(f"Skipping extraction for {resume_path.name} (unchanged -> {existing_json.name})")
            resume_profile = ResumeProfile.model_validate_json(existing_json.read_text())

    if resume_profile is None:
        log.info(f"Extracting resume {resume_path.name} ...")
        try:
            resume_profile = extract_resume_profile(client, settings.extraction_model, str(resume_path))
        except ResumeExtractionError as exc:
            log.error(str(exc))
            sys.exit(1)
        except Exception as exc:  # noqa: BLE001
            log.error(f"Resume extraction failed: {exc}")
            sys.exit(1)

        slug = slugify(resume_path.stem)
        out_path = DATA_RESUME_DIR / f"{slug}.json"
        out_path.write_text(resume_profile.model_dump_json(indent=2))
        manifest.record(resume_path.name, content_hash, slug)
        manifest.save()
        log.info(f"  -> saved {out_path.relative_to(PROJECT_ROOT)}")

    log.info(f"Extracted {len(resume_profile.skills)} skills from resume.")
    log.info("Building gap analysis against market data...")
    try:
        analysis = build_gap_analysis(client, settings.reasoning_model, resume_profile, market)
    except Exception as exc:  # noqa: BLE001
        log.error(f"Gap analysis generation failed: {exc}")
        sys.exit(1)

    analysis_json_path = DATA_ANALYSIS_DIR / "gap-analysis.json"
    analysis_json_path.write_text(analysis.model_dump_json(indent=2))

    report_md = render_gap_report_md(analysis)
    report_path = REPORTS_DIR / "gap-analysis.md"
    report_path.write_text(report_md)

    log.info(f"Wrote {analysis_json_path.relative_to(PROJECT_ROOT)}")
    log.info(f"Wrote {report_path.relative_to(PROJECT_ROOT)}")
    print(
        f"Gap analysis complete: {len(analysis.critical_gaps)} critical gap(s), "
        f"{len(analysis.nice_to_have_gaps)} nice-to-have gap(s)."
    )
    print(f"Report: {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

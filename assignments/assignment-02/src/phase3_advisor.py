"""
Phase 3: Application Advisor — CLI entry point.

Usage:
    python -m src.phase3_advisor path/to/new-posting.pdf \\
        [--resume data/resume/<slug>.json] \\
        [--market-analysis data/analysis/market-analysis.json] \\
        [--verbose]

Takes a NEW job posting PDF (one not in your original Phase 1 set of 8+) and,
using everything built up in Phases 1 and 2, produces a single-page HTML
application report covering all five required sections: legitimacy
assessment (via the WHOIS/RDAP + web-search agent), fit assessment (scored
to actively encourage applying), resume adaptation, cover letter guidance,
and interview prep.

Pipeline (reuses Phase 1/2 building blocks throughout, per the assignment's
"compose existing pieces" guidance):
    1. Extract the new posting -> JobPosting        (src.extract_job, Phase 1)
    2. Load resume + market analysis                (Phase 2 / Phase 1 outputs)
    3. Research the company via web search           (src.company_research, Phase 1)
    4. Assess legitimacy (web_search + WHOIS/RDAP)    (src.legitimacy_agent)
    5. Score fit against the resume                   (src.fit_scoring)
    6. Generate resume/cover-letter/interview sections (src.advisor_content)
    7. Render + write reports/application-report.html

Every step degrades independently (per the assignment's safety/reliability
requirements): if company research, legitimacy, or any narrative section
fails, the run logs a warning and still produces a complete report with
whatever it has, rather than crashing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from src import logging_utils as log
from src.advisor_content import (
    generate_cover_letter_guidance,
    generate_interview_prep,
    generate_resume_adaptation,
)
from src.company_research import research_company
from src.config import ConfigError, get_client, load_settings
from src.extract_job import extract_job_posting
from src.fit_scoring import score_fit
from src.legitimacy_agent import check_legitimacy
from src.pdf_utils import PDFExtractionError
from src.report_html import render_application_report_html
from src.schemas import ApplicationReport, LegitimacyCheck, MarketAnalysis, ResumeProfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RESUME_DIR = PROJECT_ROOT / "data" / "resume"
DATA_ANALYSIS_DIR = PROJECT_ROOT / "data" / "analysis"
REPORTS_DIR = PROJECT_ROOT / "reports"
DEFAULT_MARKET_ANALYSIS = DATA_ANALYSIS_DIR / "market-analysis.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Phase 3: Application Advisor — analyze one new job posting PDF"
    )
    parser.add_argument(
        "posting_pdf",
        help="Path to the NEW job posting PDF to evaluate (not one of your original Phase 1 set).",
    )
    parser.add_argument(
        "--resume",
        default=None,
        help="Path to a Phase 2 resume JSON (data/resume/<slug>.json) — NOT the raw PDF/docx. "
        "Defaults to the most recently modified resume JSON in data/resume/.",
    )
    parser.add_argument(
        "--market-analysis",
        default=str(DEFAULT_MARKET_ANALYSIS),
        help=f"Path to Phase 1's market-analysis.json (default: "
        f"{DEFAULT_MARKET_ANALYSIS.relative_to(PROJECT_ROOT)}).",
    )
    parser.add_argument("--verbose", "--debug", dest="verbose", action="store_true")
    return parser.parse_args()


def _find_resume_json(resume_arg: str | None) -> Path:
    if resume_arg:
        path = Path(resume_arg)
        if path.exists() and path.suffix == ".json":
            return path
        log.warn(f"'{resume_arg}' not found directly — falling back to most recent resume JSON.")

    candidates = sorted(DATA_RESUME_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    candidates = [c for c in candidates if c.name != "_manifest.json"]
    if not candidates:
        log.error(
            f"No resume JSONs found in {DATA_RESUME_DIR.relative_to(PROJECT_ROOT)}. "
            "Run Phase 2 first: python -m src.phase2_gap_analysis --resume <path>"
        )
        sys.exit(1)
    log.info(f"Using resume: {candidates[0].relative_to(PROJECT_ROOT)}")
    return candidates[0]


def main() -> None:
    args = parse_args()
    log.set_verbose(args.verbose)

    try:
        settings = load_settings()
    except ConfigError as exc:
        log.error(str(exc))
        sys.exit(1)

    client = get_client(settings)

    resume_json_path = _find_resume_json(args.resume)
    resume = ResumeProfile.model_validate_json(resume_json_path.read_text())

    market: MarketAnalysis | None = None
    market_path = Path(args.market_analysis)
    if market_path.exists():
        market = MarketAnalysis.model_validate_json(market_path.read_text())
        log.debug(f"Loaded market analysis: {market.postings_analyzed} postings")
    else:
        log.warn(
            f"Market analysis not found at {market_path} — continuing without market context "
            "(run Phase 1 first for a fuller report). Run Phase 1 first: "
            "python -m src.phase1_market --postings-dir postings/"
        )

    log.info(f"Extracting new posting: {args.posting_pdf}")
    try:
        posting = extract_job_posting(client, settings.extraction_model, args.posting_pdf)
    except PDFExtractionError as exc:
        log.error(str(exc))
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001 - never crash with a raw traceback
        log.error(f"Extraction failed for {args.posting_pdf}: {exc}")
        sys.exit(1)
    log.info(f"  -> {posting.job_title} @ {posting.company_name}")

    log.info(f"Researching {posting.company_name} ...")
    try:
        posting.company_research = research_company(
            client, settings.reasoning_model, settings.tavily_api_key,
            posting.company_name, posting.job_title,
        )
    except Exception as exc:  # noqa: BLE001 - graceful degradation, per spec
        log.warn(f"Company research failed for {posting.company_name}: {exc}")
        posting.company_research.research_failed = True

    log.info(f"Assessing legitimacy of {posting.company_name} ...")
    posting_summary = (
        f"{posting.job_title} at {posting.company_name}, location: {posting.location}, "
        f"remote_status: {posting.remote_status}, salary: {posting.salary.raw_text}, "
        f"contact/how-to-apply not separately extracted."
    )
    try:
        legitimacy = check_legitimacy(
            client, settings.reasoning_model, settings.tavily_api_key,
            posting.company_name, posting.job_title, posting_summary,
        )
    except Exception as exc:  # noqa: BLE001 - never let this crash the whole report
        log.warn(f"Legitimacy check failed for {posting.company_name}: {exc}")
        legitimacy = LegitimacyCheck(
            company_name=posting.company_name,
            verdict="uncertain",
            recommendation=(
                "The legitimacy check could not be completed for this run — proceed with "
                "caution and verify this company independently before sharing personal "
                "information."
            ),
            research_failed=True,
        )
    log.debug(f"  legitimacy verdict: {legitimacy.verdict}")

    log.info("Scoring fit against resume ...")
    fit = score_fit(client, settings.reasoning_model, resume, posting)
    log.debug(f"  fit: {fit.overall_score}/100 ({fit.band_label})")

    log.info("Generating resume adaptation suggestions ...")
    resume_adaptation = generate_resume_adaptation(client, settings.reasoning_model, resume, posting, fit)

    log.info("Generating cover letter guidance ...")
    cover_letter_guidance = generate_cover_letter_guidance(
        client, settings.reasoning_model, resume, posting, fit, legitimacy
    )

    log.info("Generating interview prep ...")
    interview_prep = generate_interview_prep(client, settings.reasoning_model, resume, posting, fit)

    report = ApplicationReport(
        job_title=posting.job_title,
        company_name=posting.company_name,
        location=posting.location,
        source_file=posting.source_file,
        resume_file=resume.source_file,
        legitimacy=legitimacy,
        fit=fit,
        resume_adaptation=resume_adaptation,
        cover_letter_guidance=cover_letter_guidance,
        interview_prep=interview_prep,
        generated_at=dt.datetime.now().isoformat(timespec="seconds"),
    )

    DATA_ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Not a mandatory output path, but handy for debugging/eval spot-checks (eval/*.md).
    analysis_json_path = DATA_ANALYSIS_DIR / "application-report.json"
    analysis_json_path.write_text(report.model_dump_json(indent=2))

    html_report = render_application_report_html(report)
    report_path = REPORTS_DIR / "application-report.html"
    report_path.write_text(html_report)

    log.info(f"Wrote {analysis_json_path.relative_to(PROJECT_ROOT)}")
    log.info(f"Wrote {report_path.relative_to(PROJECT_ROOT)}")
    print(f"Application report complete: {posting.job_title} @ {posting.company_name}")
    print(f"Fit: {fit.overall_score:.0f}/100 ({fit.band_label}) — {fit.recommendation}")
    print(f"Legitimacy: {legitimacy.verdict} — {legitimacy.recommendation or legitimacy.rationale}")
    print(f"Report: {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

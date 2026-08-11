"""
EXTRA / BONUS — not part of the required Phase 3 flow.

The assignment's Phase 3 takes ONE new posting PDF and produces
reports/application-report.html (see src/phase3_advisor.py for that).

This script is an additional utility that reuses the same fit_scoring.py /
legitimacy_agent.py building blocks to rank every posting already in
data/jobs/ (from Phase 1) by fit against your resume, in one batch — useful
for browsing your whole existing posting set at once instead of one at a time.

Usage:
    python -m src.bonus_batch_advisor --resume data/resume/<slug>.json [--verbose]

Writes:
    data/analysis/application-advisory.json
    reports/application-advisory.html
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from src import logging_utils as log
from src.config import ConfigError, get_client, load_settings
from src.fit_scoring import score_fit
from src.legitimacy_agent import check_legitimacy
from src.report_html import render_advisory_html
from src.schemas import ApplicationAdvisory, ApplicationAdvisoryReport, JobPosting, ResumeProfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_JOBS_DIR = PROJECT_ROOT / "data" / "jobs"
DATA_RESUME_DIR = PROJECT_ROOT / "data" / "resume"
DATA_ANALYSIS_DIR = PROJECT_ROOT / "data" / "analysis"
REPORTS_DIR = PROJECT_ROOT / "reports"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bonus: rank all Phase 1 postings by fit")
    parser.add_argument(
        "--resume",
        required=True,
        help="Path to a Phase 2 resume JSON (data/resume/<slug>.json) — NOT the raw PDF/docx.",
    )
    parser.add_argument(
        "--jobs-dir",
        default=str(DATA_JOBS_DIR),
        help=f"Directory of Phase 1 posting JSONs (default: {DATA_JOBS_DIR.relative_to(PROJECT_ROOT)})",
    )
    parser.add_argument("--verbose", "--debug", dest="verbose", action="store_true")
    return parser.parse_args()


def _find_resume_json(resume_arg: str) -> Path:
    path = Path(resume_arg)
    if path.exists() and path.suffix == ".json":
        return path

    candidates = sorted(DATA_RESUME_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    candidates = [c for c in candidates if c.name != "_manifest.json"]
    if not candidates:
        log.error(
            f"Resume JSON not found at {resume_arg}, and no resume JSONs exist in "
            f"{DATA_RESUME_DIR.relative_to(PROJECT_ROOT)}. Run Phase 2 first."
        )
        sys.exit(1)
    log.warn(f"'{resume_arg}' not found directly — using most recent: {candidates[0].name}")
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

    jobs_dir = Path(args.jobs_dir)
    posting_files = sorted(p for p in jobs_dir.glob("*.json") if p.name != "_manifest.json")
    if not posting_files:
        log.error(
            f"No posting JSONs found in {jobs_dir}. Run Phase 1 first: "
            "python -m src.phase1_market --postings-dir postings/"
        )
        sys.exit(1)

    DATA_ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    advisories: list[ApplicationAdvisory] = []
    for pf in posting_files:
        posting = JobPosting.model_validate_json(pf.read_text())
        log.info(f"Evaluating {posting.job_title} @ {posting.company_name} ...")

        fit = score_fit(client, settings.reasoning_model, resume, posting)
        log.debug(f"  fit score: {fit.overall_score} ({fit.band})")

        try:
            legitimacy = check_legitimacy(
                client, settings.reasoning_model, settings.tavily_api_key,
                posting.company_name, posting.job_title,
            )
        except Exception as exc:  # noqa: BLE001 - never let one bad company crash the run
            log.warn(f"Legitimacy check failed for {posting.company_name}: {exc}")
            from src.schemas import LegitimacyCheck
            legitimacy = LegitimacyCheck(company_name=posting.company_name, research_failed=True)

        log.debug(f"  legitimacy verdict: {legitimacy.verdict}")

        advisories.append(
            ApplicationAdvisory(
                job_title=posting.job_title,
                company_name=posting.company_name,
                location=posting.location,
                source_file=posting.source_file,
                fit=fit,
                legitimacy=legitimacy,
            )
        )

    advisories.sort(key=lambda a: a.fit.overall_score, reverse=True)

    report = ApplicationAdvisoryReport(
        resume_file=resume.source_file,
        postings_evaluated=len(advisories),
        advisories=advisories,
        generated_at=dt.datetime.now().isoformat(timespec="seconds"),
    )

    analysis_json_path = DATA_ANALYSIS_DIR / "application-advisory.json"
    analysis_json_path.write_text(report.model_dump_json(indent=2))

    html_report = render_advisory_html(report)
    report_path = REPORTS_DIR / "application-advisory.html"
    report_path.write_text(html_report)

    log.info(f"Wrote {analysis_json_path.relative_to(PROJECT_ROOT)}")
    log.info(f"Wrote {report_path.relative_to(PROJECT_ROOT)}")
    print(f"Batch advisory complete: {len(advisories)} posting(s) evaluated.")
    if advisories:
        top = advisories[0]
        print(f"Top match: {top.job_title} @ {top.company_name} ({top.fit.overall_score:.0f}/100)")
    print(f"Report: {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

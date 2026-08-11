"""Extract a structured JobPosting from a single job-posting PDF."""

from __future__ import annotations

import datetime as dt

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.pdf_utils import estimate_capture_date, extract_text
from src.schemas import JobPosting


def extract_job_posting(
    client: OpenAI,
    model: str,
    pdf_path: str,
) -> JobPosting:
    text = extract_text(pdf_path)
    capture_date, capture_note = estimate_capture_date(pdf_path)
    today = dt.date.today()

    system_prompt = (
        "You extract structured data from job posting text for a job-search assistant. "
        "Only extract information that is actually present in the posting. "
        "If a field is not mentioned, use null (or an empty list for list fields) rather "
        "than guessing or inferring a plausible-sounding value. Do not hallucinate.\n\n"
        "IMPORTANT for required_skills / preferred_skills: these lists are for concrete "
        "technical skills and technologies ONLY (e.g. 'Python', 'React', 'AWS', 'system "
        "design', 'API design'). Do NOT put the following into these lists even if the "
        "posting mentions them: degree/education requirements (put those in "
        "education_requirements instead), work-authorization or eligibility statements "
        "(e.g. 'eligible to work in Canada'), years-of-experience statements (those "
        "belong in experience_level), or generic soft-skill phrases like 'communication "
        "skills' or 'problem-solving skills' unless the posting frames them as a named, "
        "specific competency rather than boilerplate."
    )
    user_prompt = f"""Extract structured data from this job posting.

IMPORTANT DATE CONTEXT:
- Today's date is {today.isoformat()}.
- This PDF was captured/saved on approximately {capture_date.isoformat()} ({capture_note}).
- If the posting shows a relative date (e.g. "Posted 3 days ago"), calculate
  posting_age_days relative to the CAPTURE date above, not today's date.
- If the posting shows an absolute date, calculate posting_age_days as the number
  of days between that date and the capture date above.
- If no date information is present in the posting at all, set posting_age_days to null.
- If you had to approximate using the capture date because no better info was
  available, set posting_age_note explaining that.

JOB POSTING TEXT:
---
{text[:12000]}
---
"""

    log.debug(f"Extracting posting: {pdf_path}")
    posting = structured_completion(
        client=client,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=JobPosting,
        schema_name="job_posting",
    )
    posting.source_file = pdf_path
    posting.extracted_at = dt.datetime.now().isoformat(timespec="seconds")

    log.debug(
        f"Extracted {len(posting.required_skills)} required skills, "
        f"{len(posting.preferred_skills)} preferred skills"
    )
    log.debug(f"Salary field: {posting.salary.raw_text or 'not found in posting'}")
    log.debug(f"posting_age_days: {posting.posting_age_days}")
    return posting
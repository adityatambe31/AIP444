"""Extract a structured ResumeProfile from a single resume file (.pdf/.docx)."""

from __future__ import annotations

import datetime as dt

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.resume_utils import extract_resume_text
from src.schemas import ResumeProfile


def extract_resume_profile(
    client: OpenAI,
    model: str,
    resume_path: str,
) -> ResumeProfile:
    text = extract_resume_text(resume_path)

    system_prompt = (
        "You extract structured data from a resume for a job-search assistant. "
        "Only extract information that is actually present. If something isn't on the "
        "resume, use null (or an empty list) rather than guessing. Do not hallucinate "
        "employers, dates, or skills.\n\n"
        "IMPORTANT for `skills`: pull skills from BOTH an explicit skills section (if any) "
        "AND from technologies named inside experience/project bullets — a resume that says "
        "'built a REST API in FastAPI deployed to AWS ECS' implies FastAPI and AWS even if "
        "they're not in a dedicated skills list. Deduplicate. Concrete technical skills and "
        "tools only (languages, frameworks, platforms, protocols, methodologies like 'CI/CD' "
        "or 'system design'). Do NOT include soft skills ('communication', 'teamwork'), degree "
        "names, or work-authorization statements.\n\n"
        "For `total_years_experience`, estimate from the date ranges in the experience section "
        "(sum non-overlapping professional roles; co-op/internship counts). If dates are too "
        "sparse to estimate, leave it null rather than guessing."
    )
    user_prompt = f"""Extract structured data from this resume.

RESUME TEXT:
---
{text[:16000]}
---
"""

    log.debug(f"Extracting resume: {resume_path}")
    profile = structured_completion(
        client=client,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=ResumeProfile,
        schema_name="resume_profile",
    )
    profile.source_file = resume_path
    profile.extracted_at = dt.datetime.now().isoformat(timespec="seconds")

    log.debug(f"Extracted {len(profile.skills)} skills, {len(profile.experience)} experience entries")
    return profile

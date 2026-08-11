"""
Phase 3 report sections 3-5: resume adaptation, cover letter guidance, and
interview prep.

Same split as everywhere else in this codebase: anything that's a lookup or
count is done in code (fit_scoring.py already computed the skill diff); these
three sections are pure judgment calls, so they're each one narrow structured
LLM call, grounded in the actual resume, posting, and pre-computed fit diff
passed in as context. Each degrades independently — one section failing
should never take down the whole report.
"""

from __future__ import annotations

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import (
    CoverLetterGuidance,
    CoverLetterGuidanceNarrative,
    FitScore,
    InterviewPrep,
    InterviewPrepNarrative,
    JobPosting,
    LegitimacyCheck,
    ResumeAdaptation,
    ResumeAdaptationNarrative,
    ResumeProfile,
)


def _condensed_resume(resume: ResumeProfile) -> dict:
    return {
        "target_roles": resume.target_roles,
        "total_years_experience": resume.total_years_experience,
        "skills": resume.skills,
        "experience": [
            {
                "title": e.title,
                "company": e.company,
                "highlights": e.highlights,
                "technologies_used": e.technologies_used,
            }
            for e in resume.experience
        ],
        "education": [e.model_dump() for e in resume.education],
        "projects": resume.projects,
        "certifications": resume.certifications,
    }


def _shared_context(resume: ResumeProfile, posting: JobPosting, fit: FitScore) -> str:
    return f"""RESUME PROFILE:
{_condensed_resume(resume)}

POSTING:
- job_title: {posting.job_title}
- company: {posting.company_name}
- required_skills: {posting.required_skills}
- preferred_skills: {posting.preferred_skills}
- key_responsibilities: {posting.key_responsibilities}
- experience_level: {posting.experience_level.model_dump()}

PRE-COMPUTED FIT DIFF (already accurate, do not recompute):
- matched_required_skills: {fit.matched_required_skills}
- missing_required_skills: {fit.missing_required_skills}
- matched_preferred_skills: {fit.matched_preferred_skills}
- missing_preferred_skills: {fit.missing_preferred_skills}
- overall_score: {fit.overall_score} ({fit.band_label})
"""


def generate_resume_adaptation(
    client: OpenAI, model: str, resume: ResumeProfile, posting: JobPosting, fit: FitScore
) -> ResumeAdaptation:
    prompt = f"""{_shared_context(resume, posting, fit)}
Suggest specific, concrete changes to tailor this resume for THIS posting. Reference actual
resume content (a specific project, role, or skill) and actual posting language — never give
generic advice like "highlight your skills" or "tailor your resume". If a missing required
skill is one the candidate likely already has evidence of in their experience/projects but
didn't label as a skill, call that out as a wording fix rather than a real gap."""

    log.debug(f"Generating resume adaptation for {posting.job_title} @ {posting.company_name}")
    try:
        narrative = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You are a resume coach. Give specific, actionable resume tailoring advice for "
                "one specific job posting. Ground every suggestion in the actual resume and "
                "posting content given — never invent resume content or posting requirements."
            ),
            user_prompt=prompt,
            schema=ResumeAdaptationNarrative,
            schema_name="resume_adaptation",
        )
        return ResumeAdaptation(summary=narrative.summary, suggestions=narrative.suggestions)
    except Exception as exc:  # noqa: BLE001 - one failed section shouldn't kill the report
        log.warn(f"Resume adaptation generation failed for {posting.job_title}: {exc}")
        return ResumeAdaptation(
            summary="Resume adaptation suggestions could not be generated for this run.",
            suggestions=[],
        )


def generate_cover_letter_guidance(
    client: OpenAI,
    model: str,
    resume: ResumeProfile,
    posting: JobPosting,
    fit: FitScore,
    legitimacy: LegitimacyCheck,
) -> CoverLetterGuidance:
    company_notes = posting.company_research.summary or ""
    culture = "; ".join(posting.company_research.culture_signals[:5])
    prompt = f"""{_shared_context(resume, posting, fit)}
COMPANY RESEARCH (may be empty — do not invent details not present here):
- summary: {company_notes}
- culture_signals: {culture}
- recent_news: {posting.company_research.recent_news[:5]}

Give cover-letter guidance for this specific role and company: what to emphasize from the
candidate's actual background, how to constructively address the biggest gap(s) if any, and
company-specific angles ONLY if the research above actually supports them (leave
company_specific_angles empty rather than inventing something)."""

    log.debug(f"Generating cover letter guidance for {posting.job_title} @ {posting.company_name}")
    try:
        narrative = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You are a career coach giving cover-letter guidance for one specific job "
                "application. Ground everything in the resume, posting, and company research "
                "actually given — never invent company facts or resume content."
            ),
            user_prompt=prompt,
            schema=CoverLetterGuidanceNarrative,
            schema_name="cover_letter_guidance",
        )
        return CoverLetterGuidance(**narrative.model_dump())
    except Exception as exc:  # noqa: BLE001
        log.warn(f"Cover letter guidance generation failed for {posting.job_title}: {exc}")
        return CoverLetterGuidance(
            key_points_to_emphasize=[],
            how_to_address_gaps="Cover letter guidance could not be generated for this run.",
            company_specific_angles=[],
        )


def generate_interview_prep(
    client: OpenAI, model: str, resume: ResumeProfile, posting: JobPosting, fit: FitScore
) -> InterviewPrep:
    prompt = f"""{_shared_context(resume, posting, fit)}
Generate interview prep for this specific posting: likely questions grounded in the posting's
ACTUAL requirements (tie each question to a specific requirement in why_likely), skills to
brush up on (prioritize missing required skills), specific things to research about the
company before the interview, and talking points connecting the candidate's REAL experience
to what this posting asks for."""

    log.debug(f"Generating interview prep for {posting.job_title} @ {posting.company_name}")
    try:
        narrative = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You are an interview coach preparing a candidate for one specific job "
                "interview. Ground every question and talking point in the actual posting and "
                "resume content given — never invent posting requirements or resume content."
            ),
            user_prompt=prompt,
            schema=InterviewPrepNarrative,
            schema_name="interview_prep",
        )
        return InterviewPrep(**narrative.model_dump())
    except Exception as exc:  # noqa: BLE001
        log.warn(f"Interview prep generation failed for {posting.job_title}: {exc}")
        return InterviewPrep(
            likely_questions=[],
            skills_to_brush_up=fit.missing_required_skills[:5],
            company_research_topics=[],
            talking_points=[],
        )

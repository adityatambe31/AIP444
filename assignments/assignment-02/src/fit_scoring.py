"""
Fit score for a single (resume, posting) pair.

Same "compute in code, narrate with LLM" split as gap_analysis.py: the score
itself is a deterministic weighted skill-overlap calculation (required skills
weighted higher than preferred), using the shared normalize_skill/skill_overlap
helpers from utils.py so this stays consistent with Phase 2's matching logic.
The LLM only writes the 1-2 sentence rationale and experience-fit note.
"""

from __future__ import annotations

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import FIT_BAND_COPY, FitScore, FitScoreNarrative, JobPosting, ResumeProfile
from src.utils import skill_overlap

REQUIRED_WEIGHT = 0.7
PREFERRED_WEIGHT = 0.3


def _weighted_score(
    matched_required: list[str],
    total_required: int,
    matched_preferred: list[str],
    total_preferred: int,
) -> float:
    required_ratio = (len(matched_required) / total_required) if total_required else 1.0
    preferred_ratio = (len(matched_preferred) / total_preferred) if total_preferred else 1.0
    score = 100 * (REQUIRED_WEIGHT * required_ratio + PREFERRED_WEIGHT * preferred_ratio)
    return round(score, 1)


def _band(score: float) -> str:
    """Assignment requirement: the system should actively encourage applying, never simply say
    'you're not qualified, don't apply' for a reasonable match — postings describe an ideal
    candidate, not a minimum bar. Bands intentionally skew encouraging."""
    if score >= 80:
        return "strong_fit"
    if score >= 50:
        return "good_fit"
    if score >= 30:
        return "stretch"
    return "growth_target"


def score_fit(
    client: OpenAI,
    model: str,
    resume: ResumeProfile,
    posting: JobPosting,
) -> FitScore:
    matched_required, missing_required = skill_overlap(resume.skills, posting.required_skills)
    matched_preferred, missing_preferred = skill_overlap(resume.skills, posting.preferred_skills)

    overall_score = _weighted_score(
        matched_required, len(posting.required_skills), matched_preferred, len(posting.preferred_skills)
    )
    band = _band(overall_score)
    band_label, recommendation = FIT_BAND_COPY[band]

    prompt = f"""Here is a resume profile and a job posting, plus a pre-computed skill-match
score. Write ONLY experience_fit_note, strengths_summary, and rationale — do not recompute the
score or skill lists, they're provided as context and already accurate.

FIT SCORE (pre-computed, 0-100, required skills weighted higher than preferred): {overall_score}
FIT BAND: {band_label} — remember: job postings describe an ideal candidate, not a strict
minimum bar. Even at a low score, find something real and specific to encourage the candidate
with in strengths_summary — never write anything that reads as "don't bother applying".
MATCHED REQUIRED SKILLS: {matched_required}
MISSING REQUIRED SKILLS: {missing_required}
MATCHED PREFERRED SKILLS: {matched_preferred}
MISSING PREFERRED SKILLS: {missing_preferred}

CANDIDATE:
- total_years_experience: {resume.total_years_experience}
- target_roles: {resume.target_roles}

POSTING:
- job_title: {posting.job_title}
- company: {posting.company_name}
- experience_level: {posting.experience_level.model_dump()}
- education_requirements: {posting.education_requirements}
"""

    log.debug(f"Scoring fit: {posting.job_title} @ {posting.company_name} -> {overall_score} ({band})")
    try:
        narrative = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You are a career coach giving a quick, honest, and encouraging fit "
                "assessment. Ground every claim in the data given — do not invent facts about "
                "the candidate or posting. Your job is to counter the common tendency of "
                "qualified candidates talking themselves out of applying over an imperfect match."
            ),
            user_prompt=prompt,
            schema=FitScoreNarrative,
            schema_name="fit_score_narrative",
        )
        experience_fit_note = narrative.experience_fit_note
        strengths_summary = narrative.strengths_summary
        rationale = narrative.rationale
    except Exception as exc:  # noqa: BLE001 - degrade to a scoreless-but-present rationale
        log.warn(f"Fit narrative generation failed for {posting.job_title}: {exc}")
        experience_fit_note = None
        strengths_summary = None
        rationale = "Narrative generation failed; score above is still deterministic/accurate."

    return FitScore(
        overall_score=overall_score,
        band=band,
        band_label=band_label,
        recommendation=recommendation,
        matched_required_skills=matched_required,
        missing_required_skills=missing_required,
        matched_preferred_skills=matched_preferred,
        missing_preferred_skills=missing_preferred,
        experience_fit_note=experience_fit_note,
        strengths_summary=strengths_summary,
        rationale=rationale,
    )

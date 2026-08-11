"""
Pydantic schemas used for LLM structured outputs.

Phase 1 schemas live here: JobPosting (per-posting extraction + company
research) and MarketAnalysis (aggregated across all postings). Phase 2 and
Phase 3 schemas will be added to this file as we build those phases, so
everything downstream can `from src.schemas import ...` from one place.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# Phase 1: Job Posting extraction
# --------------------------------------------------------------------------

class SalaryRange(BaseModel):
    min_amount: Optional[float] = Field(
        None, description="Minimum salary if listed, else null."
    )
    max_amount: Optional[float] = Field(
        None, description="Maximum salary if listed, else null."
    )
    currency: Optional[str] = Field(
        None, description="e.g. 'CAD', 'USD'. Null if not determinable."
    )
    period: Optional[Literal["yearly", "hourly", "monthly", "contract"]] = Field(
        None, description="Pay period, null if not listed."
    )
    raw_text: Optional[str] = Field(
        None, description="The salary text as it literally appeared in the posting, if any."
    )


class ExperienceLevel(BaseModel):
    seniority: Optional[str] = Field(
        None, description="e.g. 'Junior', 'Mid', 'Senior', 'Staff'. Null if not stated."
    )
    min_years: Optional[float] = Field(None, description="Minimum years of experience required.")
    max_years: Optional[float] = Field(None, description="Maximum years mentioned, if a range.")


class CompanyResearch(BaseModel):
    """Populated by the web-search tool-calling step, not by direct extraction."""

    summary: Optional[str] = Field(
        None, description="Short synthesized summary of the company from search results."
    )
    company_size: Optional[str] = Field(None, description="e.g. '50-200 employees', if found.")
    industry: Optional[str] = Field(None, description="Industry/sector, if found.")
    recent_news: list[str] = Field(
        default_factory=list, description="Notable recent news items (layoffs, funding, launches)."
    )
    culture_signals: list[str] = Field(
        default_factory=list,
        description="Observations about culture from reviews/blogs/social media.",
    )
    sources: list[str] = Field(
        default_factory=list, description="URLs the LLM used to build this research."
    )
    research_failed: bool = Field(
        False, description="True if web search failed/returned nothing usable for this company."
    )


class JobPosting(BaseModel):
    # -- identity --
    job_title: str
    company_name: str
    location: Optional[str] = Field(None, description="City/region, or null if not listed.")
    remote_status: Optional[Literal["remote", "hybrid", "onsite", "not listed"]] = "not listed"

    # -- posting age --
    posting_age_days: Optional[int] = Field(
        None,
        description=(
            "Age of the posting in days, computed relative to the capture date "
            "(or extraction date if capture date is unknown). Null if no date info present."
        ),
    )
    posting_age_note: Optional[str] = Field(
        None,
        description=(
            "Set when posting_age_days is an approximation, e.g. 'capture date unknown, "
            "used extraction date instead'."
        ),
    )

    # -- requirements --
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_level: ExperienceLevel = Field(default_factory=ExperienceLevel)
    education_requirements: Optional[str] = Field(None, description="Null if not listed.")

    # -- compensation & role --
    salary: SalaryRange = Field(default_factory=SalaryRange)
    key_responsibilities: list[str] = Field(default_factory=list)

    # -- research (filled in by the company-research tool step) --
    company_research: CompanyResearch = Field(default_factory=CompanyResearch)

    # -- provenance / bookkeeping --
    source_file: Optional[str] = Field(None, description="Original PDF filename.")
    extracted_at: Optional[str] = Field(None, description="ISO timestamp of extraction.")


# --------------------------------------------------------------------------
# Phase 1: Aggregated market analysis
# --------------------------------------------------------------------------

class SkillFrequency(BaseModel):
    skill: str
    count: int
    percent_of_postings: float


class MarketAnalysis(BaseModel):
    postings_analyzed: int
    top_required_skills: list[SkillFrequency] = Field(default_factory=list)
    top_preferred_skills: list[SkillFrequency] = Field(default_factory=list)
    typical_experience: Optional[str] = Field(
        None, description="Narrative summary of typical experience/seniority across postings."
    )
    typical_education: Optional[str] = None
    salary_summary: Optional[str] = Field(
        None, description="Narrative summary of salary ranges observed (where listed)."
    )
    common_responsibilities: list[str] = Field(default_factory=list)
    notable_trends: list[str] = Field(default_factory=list)
    culture_and_industry_expectations: list[str] = Field(default_factory=list)
    generated_at: Optional[str] = None


# --------------------------------------------------------------------------
# Phase 2: Resume extraction
# --------------------------------------------------------------------------

class ResumeExperienceEntry(BaseModel):
    title: Optional[str] = Field(None, description="Job title as listed on the resume.")
    company: Optional[str] = None
    start_date: Optional[str] = Field(None, description="As written on the resume, e.g. 'Jan 2024'.")
    end_date: Optional[str] = Field(None, description="As written on the resume, or 'Present'.")
    highlights: list[str] = Field(
        default_factory=list, description="Bullet points describing what was done, verbatim-ish."
    )
    technologies_used: list[str] = Field(
        default_factory=list, description="Technologies/skills explicitly tied to this role."
    )


class ResumeEducationEntry(BaseModel):
    program: Optional[str] = Field(None, description="e.g. 'Computer Programming & Analysis'.")
    institution: Optional[str] = None
    graduation: Optional[str] = Field(None, description="As written, e.g. 'Expected Sept 2026'.")
    gpa: Optional[str] = None


class ResumeProfile(BaseModel):
    """Structured extraction of a resume, mirroring the granularity of JobPosting
    so the two can be diffed skill-for-skill in gap_analysis.py."""

    full_name: Optional[str] = None
    target_roles: list[str] = Field(
        default_factory=list,
        description="Role titles/tracks implied by the resume content (e.g. from a summary line "
        "or the roles previously held). Null/empty if not inferable.",
    )
    total_years_experience: Optional[float] = Field(
        None, description="Best-effort estimate of total professional experience in years."
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Every concrete technical skill/technology listed anywhere on the resume "
        "(skills section AND pulled out of experience bullets). Deduplicated, technical only — "
        "same exclusion rules as JobPosting.required_skills (no soft skills, no degree/eligibility "
        "statements).",
    )
    experience: list[ResumeExperienceEntry] = Field(default_factory=list)
    education: list[ResumeEducationEntry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    projects: list[str] = Field(
        default_factory=list, description="Short names/descriptions of notable personal/academic projects."
    )
    source_file: Optional[str] = None
    extracted_at: Optional[str] = None


# --------------------------------------------------------------------------
# Phase 2: Gap analysis
# --------------------------------------------------------------------------

class SkillGap(BaseModel):
    skill: str
    market_percent: float = Field(
        description="% of analyzed postings requiring/preferring this skill (from MarketAnalysis)."
    )
    postings_count: int = Field(description="Raw count of postings this skill appeared in.")
    tier: Literal["required", "preferred"] = Field(
        description="Whether this skill came from postings' required or preferred lists."
    )


class GapAnalysisNarrative(BaseModel):
    """The ONLY fields the LLM is asked to produce for gap analysis. Everything else in
    GapAnalysisReport (matched skills, gap lists, market %) is computed deterministically
    in code and merged in afterward — asking the model to also re-emit that data made the
    combined schema too complex for strict structured-output mode on some providers."""

    overall_fit_summary: Optional[str] = Field(
        None, description="1-2 paragraph honest assessment of how well the resume currently matches "
        "the analyzed market segment."
    )
    priority_recommendations: list[str] = Field(
        default_factory=list,
        description="Ranked, concrete actions (highest impact first) — e.g. 'add AWS to your resume "
        "if you've used it in coursework' or 'take a short course in X, it's in 75% of postings'.",
    )
    resume_presentation_notes: list[str] = Field(
        default_factory=list,
        description="Notes on skills the candidate likely HAS (based on experience bullets/projects) "
        "but hasn't surfaced as explicit skills — a presentation/wording fix, not a real gap.",
    )
    experience_level_fit: Optional[str] = Field(
        None, description="How the resume's apparent seniority compares to typical_experience in the "
        "market analysis."
    )


class GapAnalysisReport(BaseModel):
    resume_file: Optional[str] = None
    market_postings_analyzed: int = 0

    # -- deterministic diff (computed in code) --
    matched_required_skills: list[str] = Field(
        default_factory=list, description="Resume skills that overlap with top required market skills."
    )
    matched_preferred_skills: list[str] = Field(default_factory=list)
    critical_gaps: list[SkillGap] = Field(
        default_factory=list,
        description="Required skills, ranked by market %, that the resume does NOT show. "
        "The core 'fix this first' list.",
    )
    nice_to_have_gaps: list[SkillGap] = Field(
        default_factory=list, description="Preferred (not required) skills the resume is missing."
    )
    resume_skills_not_in_market_top: list[str] = Field(
        default_factory=list,
        description="Skills on the resume that didn't show up in the top market skill list — not a "
        "gap, just informational (could be a differentiator or could be irrelevant).",
    )

    # -- LLM narrative synthesis --
    overall_fit_summary: Optional[str] = Field(
        None, description="1-2 paragraph honest assessment of how well the resume currently matches "
        "the analyzed market segment."
    )
    priority_recommendations: list[str] = Field(
        default_factory=list,
        description="Ranked, concrete actions (highest impact first) — e.g. 'add AWS to your resume "
        "if you've used it in coursework' or 'take a short course in X, it's in 75% of postings'.",
    )
    resume_presentation_notes: list[str] = Field(
        default_factory=list,
        description="Notes on skills the candidate likely HAS (based on experience bullets/projects) "
        "but hasn't surfaced as explicit skills — a presentation/wording fix, not a real gap.",
    )
    experience_level_fit: Optional[str] = Field(
        None, description="How the resume's apparent seniority compares to typical_experience in the "
        "market analysis."
    )
    generated_at: Optional[str] = None


# --------------------------------------------------------------------------
# Phase 3: Legitimacy check
# --------------------------------------------------------------------------

class LegitimacyNarrative(BaseModel):
    """The ONLY fields the LLM produces for a legitimacy check. Domain/registrar/age
    come from the domain_lookup tool result and are merged in code — kept out of this
    schema for the same reason GapAnalysisNarrative is split out: fewer fields, less
    nesting, avoids OpenRouter's strict-mode 'schema too complex' rejection."""

    verdict: Literal["likely_legitimate", "uncertain", "suspicious"]
    red_flags: list[str] = Field(
        default_factory=list,
        description="Specific concerns found, WITH evidence (e.g. 'domain registered 12 days "
        "ago (2026-07-29)', 'no LinkedIn company page or news coverage found', 'contact email "
        "uses a generic gmail.com address rather than the company domain'). Empty if none found.",
    )
    green_flags: list[str] = Field(
        default_factory=list,
        description="Specific positive signals found, WITH evidence (e.g. 'domain registered "
        "since 2000-03-07 (9,600+ days)', 'active LinkedIn company page and recent news "
        "coverage', 'salary range matches market data'). Empty if none found.",
    )
    recommendation: str = Field(
        description="A short, direct recommendation to the applicant. If verdict is "
        "'suspicious', lead with a clear warning not to submit personal information. If "
        "'likely_legitimate', say so plainly. If 'uncertain', say what's unverified and "
        "suggest caution — never guess a verdict you don't have evidence for."
    )
    rationale: str = Field(
        description="1-3 sentence explanation for the verdict, grounded only in what the tools "
        "actually returned — never invent findings."
    )


class LegitimacyCheck(BaseModel):
    company_name: str
    domain: Optional[str] = None
    registrar: Optional[str] = None
    registrant_org: Optional[str] = Field(
        None, description="WHOIS/RDAP registrant organization, if not privacy-redacted."
    )
    country: Optional[str] = Field(None, description="WHOIS/RDAP registrant country, if available.")
    domain_age_days: Optional[int] = None
    domain_created: Optional[str] = None
    verdict: Literal["likely_legitimate", "uncertain", "suspicious"] = "uncertain"
    red_flags: list[str] = Field(default_factory=list)
    green_flags: list[str] = Field(
        default_factory=list, description="Specific positive signals found, with evidence."
    )
    recommendation: Optional[str] = Field(
        None,
        description="One of: 'This posting appears legitimate.' / 'Proceed with caution — we "
        "couldn't verify the company.' / 'This posting shows multiple signs of being "
        "fraudulent — do not submit personal information.' (or a close paraphrase).",
    )
    rationale: Optional[str] = None
    sources: list[str] = Field(default_factory=list)
    research_failed: bool = Field(
        False, description="True if WHOIS/web search failed or returned nothing usable."
    )


# --------------------------------------------------------------------------
# Phase 3: Fit scoring
#
# The assignment requires the scoring system to actively encourage applying —
# job postings describe ideal candidates, not minimum bars — so the score is
# paired with a band + recommendation rather than a bare number. Score bands:
#   80+     strong_fit      "Strong fit, you should definitely apply"
#   50-79   good_fit        "Good fit, apply and highlight your strengths"
#   30-49   stretch         "Worth applying if the role excites you"
#   <30     growth_target   "Consider this a growth target, not a dead end"
# --------------------------------------------------------------------------

FIT_BAND_COPY: dict[str, tuple[str, str]] = {
    "strong_fit": (
        "Strong fit",
        "You meet nearly everything this posting asks for — you should definitely apply.",
    ),
    "good_fit": (
        "Good fit",
        "You meet the core requirements. Apply and lead with your strengths in the application.",
    ),
    "stretch": (
        "Stretch",
        "This is a stretch, but worth applying if the role excites you — here's how to "
        "position yourself around the gaps below.",
    ),
    "growth_target": (
        "Growth target",
        "There are real gaps here. Treat this posting as a target to grow toward rather than "
        "a reason not to apply elsewhere — remember postings describe an ideal, not a minimum.",
    ),
}


class FitScoreNarrative(BaseModel):
    """LLM-only fields for fit scoring — the score/band/skill lists are computed
    deterministically in code and merged in afterward (same split as gap analysis)."""

    experience_fit_note: Optional[str] = Field(
        None, description="1-2 sentences on how the resume's seniority/years compares to what "
        "this specific posting asks for."
    )
    strengths_summary: str = Field(
        description="1-2 encouraging but honest sentences on what makes this candidate a "
        "plausible applicant, grounded only in the provided skill/experience data — even when "
        "the score is low, name something real the candidate brings."
    )
    rationale: str = Field(
        description="1-2 sentence explanation of the fit score, grounded only in the provided "
        "skill diff and experience data."
    )


class FitScore(BaseModel):
    overall_score: float = Field(description="0-100. Weighted: required-skill overlap counts more "
        "than preferred-skill overlap.")
    band: Literal["strong_fit", "good_fit", "stretch", "growth_target"] = "growth_target"
    band_label: str = ""
    recommendation: str = ""
    matched_required_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    matched_preferred_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    experience_fit_note: Optional[str] = None
    strengths_summary: Optional[str] = None
    rationale: Optional[str] = None


# --------------------------------------------------------------------------
# Phase 3: Resume adaptation / cover letter guidance / interview prep
# (report sections 3-5; LLM-generated, grounded in resume + posting + fit diff)
# --------------------------------------------------------------------------

class ResumeAdaptationSuggestion(BaseModel):
    area: str = Field(description="What part of the resume this touches, e.g. 'Skills section', "
        "'Project: Order Service', 'Summary line'.")
    suggestion: str = Field(description="A concrete, specific change — not generic advice. "
        "E.g. 'Move Python and Postgres to the top of your skills list; this posting lists "
        "both as required and your resume currently buries them below soft skills.'")


class ResumeAdaptationNarrative(BaseModel):
    summary: str = Field(description="1-2 sentence overview of the adaptation strategy for this "
        "specific posting.")
    suggestions: list[ResumeAdaptationSuggestion] = Field(
        default_factory=list,
        description="3-6 concrete, specific suggestions tied to actual resume content and "
        "actual posting requirements — never generic ('highlight your skills').",
    )


class ResumeAdaptation(ResumeAdaptationNarrative):
    pass


class CoverLetterGuidanceNarrative(BaseModel):
    key_points_to_emphasize: list[str] = Field(
        default_factory=list,
        description="3-5 specific things from the candidate's actual background to emphasize "
        "for this role, tied to concrete resume content.",
    )
    how_to_address_gaps: Optional[str] = Field(
        None, description="1-2 sentences on how to frame the candidate's biggest gap(s) "
        "constructively, if any exist."
    )
    company_specific_angles: list[str] = Field(
        default_factory=list,
        description="1-3 angles specific to this company (from research/legitimacy findings), "
        "e.g. a recent product launch or stated values to connect to. Empty if no usable "
        "company-specific findings exist — do not invent any.",
    )


class CoverLetterGuidance(CoverLetterGuidanceNarrative):
    pass


class InterviewPrepQuestion(BaseModel):
    question: str
    why_likely: Optional[str] = Field(
        None, description="Why this question is likely, tied to a specific posting requirement."
    )


class InterviewPrepNarrative(BaseModel):
    likely_questions: list[InterviewPrepQuestion] = Field(
        default_factory=list, description="4-6 likely interview questions grounded in the "
        "posting's actual requirements and the candidate's actual background."
    )
    skills_to_brush_up: list[str] = Field(
        default_factory=list, description="Specific skills/technologies to review before the "
        "interview, prioritizing required skills the candidate is weaker on."
    )
    company_research_topics: list[str] = Field(
        default_factory=list, description="Specific things to research about the company before "
        "the interview."
    )
    talking_points: list[str] = Field(
        default_factory=list, description="Specific ways to connect the candidate's real "
        "experience to what this posting is asking for."
    )


class InterviewPrep(InterviewPrepNarrative):
    pass


# --------------------------------------------------------------------------
# Phase 3: Application report — ONE new posting, all 5 required sections
# --------------------------------------------------------------------------

class ApplicationReport(BaseModel):
    job_title: str
    company_name: str
    location: Optional[str] = None
    source_file: Optional[str] = None
    resume_file: Optional[str] = None
    legitimacy: LegitimacyCheck
    fit: FitScore
    resume_adaptation: ResumeAdaptation
    cover_letter_guidance: CoverLetterGuidance
    interview_prep: InterviewPrep
    generated_at: Optional[str] = None


# --------------------------------------------------------------------------
# Bonus/extra: batch advisory across ALL Phase 1 postings, ranked by fit.
# Not part of the required Phase 3 flow (which takes ONE new posting and
# produces reports/application-report.html) — this is an additional utility
# (src/bonus_batch_advisor.py) for browsing your whole existing posting set
# at once. See README "Extras" section.
# --------------------------------------------------------------------------

class ApplicationAdvisory(BaseModel):
    job_title: str
    company_name: str
    location: Optional[str] = None
    source_file: Optional[str] = None
    fit: FitScore
    legitimacy: LegitimacyCheck


class ApplicationAdvisoryReport(BaseModel):
    resume_file: Optional[str] = None
    postings_evaluated: int = 0
    advisories: list[ApplicationAdvisory] = Field(
        default_factory=list, description="Sorted by fit.overall_score, descending."
    )
    generated_at: Optional[str] = None

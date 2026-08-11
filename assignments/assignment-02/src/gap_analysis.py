"""
Compare a ResumeProfile against a MarketAnalysis (from Phase 1) and produce a
triaged GapAnalysisReport.

Same split as market_report.py: the skill DIFF (matched / missing / market %)
is computed deterministically in code — that's a set-membership problem, not
something to hand to an LLM and hope it counts correctly. The LLM is then
given the computed diff plus the resume's experience/project context and
asked only for the parts that need judgment: an honest fit summary, ranked
recommendations, and spotting skills the candidate likely already has but
hasn't surfaced in their skills list (a wording/presentation issue, not a
real gap).
"""
from __future__ import annotations

import datetime as dt

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import GapAnalysisNarrative, GapAnalysisReport, MarketAnalysis, ResumeProfile, SkillFrequency, SkillGap
from src.utils import normalize_skill


def _normalize_skill(skill: str) -> str:
    return normalize_skill(skill)


def _diff_skills(
    resume_skills_normalized: set[str],
    market_skills: list[SkillFrequency],
    tier: str,
) -> tuple[list[str], list[SkillGap]]:
    """Returns (matched display names, gap list) for one tier (required/preferred)."""
    matched: list[str] = []
    gaps: list[SkillGap] = []
    for sf in market_skills:
        norm = _normalize_skill(sf.skill)
        if norm in resume_skills_normalized:
            matched.append(sf.skill)
        else:
            gaps.append(
                SkillGap(
                    skill=sf.skill,
                    market_percent=sf.percent_of_postings,
                    postings_count=sf.count,
                    tier=tier,  # type: ignore[arg-type]
                )
            )
    # Rank gaps by market prevalence, highest first — that's the triage.
    gaps.sort(key=lambda g: g.market_percent, reverse=True)
    return matched, gaps


def build_gap_analysis(
    client: OpenAI,
    model: str,
    resume: ResumeProfile,
    market: MarketAnalysis,
) -> GapAnalysisReport:
    resume_norm = {_normalize_skill(s) for s in resume.skills if s.strip()}
    market_top_norm = {
        _normalize_skill(sf.skill)
        for sf in (market.top_required_skills + market.top_preferred_skills)
    }

    matched_required, critical_gaps = _diff_skills(
        resume_norm, market.top_required_skills, "required"
    )
    matched_preferred, nice_to_have_gaps = _diff_skills(
        resume_norm, market.top_preferred_skills, "preferred"
    )

    resume_extra = [
        s for s in resume.skills if s.strip() and _normalize_skill(s) not in market_top_norm
    ]

    condensed_resume = {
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

    prompt = f"""Here is a resume profile and a pre-computed skill gap diff against a job
market analysis of {market.postings_analyzed} real postings. Write ONLY the narrative
fields requested by the schema: overall_fit_summary, priority_recommendations,
resume_presentation_notes, and experience_level_fit.

Do NOT recompute the skill diff — matched/missing skills and their market % are already
computed and accurate, provided below purely as context. Base every claim only on the data
given — do not invent facts about the candidate.

For resume_presentation_notes specifically: look at the experience/project bullets and
technologies_used for signs the candidate has actually used a skill that's listed as a gap
below but just didn't add it to their skills list. That's a wording fix, call it out
separately from real gaps (things they'd genuinely need to learn).

MARKET CONTEXT:
- typical_experience: {market.typical_experience}
- typical_education: {market.typical_education}

DETERMINISTIC SKILL DIFF (already computed, do not recompute, context only):
- matched_required_skills: {matched_required}
- matched_preferred_skills: {matched_preferred}
- critical_gaps (required skills missing, ranked by market %): {[g.model_dump() for g in critical_gaps]}
- nice_to_have_gaps (preferred skills missing, ranked by market %): {[g.model_dump() for g in nice_to_have_gaps]}

RESUME PROFILE:
{condensed_resume}
"""

    log.debug(f"Building gap analysis for {resume.source_file}")
    narrative = structured_completion(
        client=client,
        model=model,
        system_prompt=(
            "You are a career coach giving a job seeker an honest, evidence-based gap "
            "analysis. Be direct about real gaps but don't invent gaps that aren't in the "
            "provided diff, and don't invent facts about the candidate not present in "
            "their resume profile."
        ),
        user_prompt=prompt,
        schema=GapAnalysisNarrative,
        schema_name="gap_analysis_narrative",
    )

    analysis = GapAnalysisReport(
        overall_fit_summary=narrative.overall_fit_summary,
        priority_recommendations=narrative.priority_recommendations,
        resume_presentation_notes=narrative.resume_presentation_notes,
        experience_level_fit=narrative.experience_level_fit,
    )
    analysis.resume_file = resume.source_file
    analysis.market_postings_analyzed = market.postings_analyzed
    analysis.matched_required_skills = matched_required
    analysis.matched_preferred_skills = matched_preferred
    analysis.critical_gaps = critical_gaps
    analysis.nice_to_have_gaps = nice_to_have_gaps
    analysis.resume_skills_not_in_market_top = resume_extra
    analysis.generated_at = dt.datetime.now().isoformat(timespec="seconds")
    return analysis


def render_gap_report_md(analysis: GapAnalysisReport) -> str:
    lines = [
        "# Resume Gap Analysis Report",
        "",
        f"*Generated: {analysis.generated_at}*  ",
        f"*Resume: {analysis.resume_file}*  ",
        f"*Benchmarked against: {analysis.market_postings_analyzed} postings*",
        "",
        "## Overall Fit",
        "",
        analysis.overall_fit_summary or "_Not enough data._",
        "",
        "## Experience Level Fit",
        "",
        analysis.experience_level_fit or "_Not enough data._",
        "",
        "## Critical Gaps (required skills you're missing)",
        "",
        "| Skill | % of postings requiring it | # postings |",
        "| :--- | ---: | ---: |",
    ]
    for g in analysis.critical_gaps:
        lines.append(f"| {g.skill} | {g.market_percent}% | {g.postings_count} |")
    if not analysis.critical_gaps:
        lines.append("| _None — resume covers all top required skills_ | | |")

    lines += [
        "",
        "## Nice-to-Have Gaps (preferred skills you're missing)",
        "",
        "| Skill | % of postings preferring it | # postings |",
        "| :--- | ---: | ---: |",
    ]
    for g in analysis.nice_to_have_gaps:
        lines.append(f"| {g.skill} | {g.market_percent}% | {g.postings_count} |")
    if not analysis.nice_to_have_gaps:
        lines.append("| _None_ | | |")

    lines += ["", "## Matched Skills (already on your resume)", ""]
    lines += [f"- {s}" for s in analysis.matched_required_skills + analysis.matched_preferred_skills] or [
        "_None matched._"
    ]

    lines += ["", "## Priority Recommendations", ""]
    lines += [f"{i + 1}. {r}" for i, r in enumerate(analysis.priority_recommendations)] or [
        "_None generated._"
    ]

    lines += ["", "## Presentation Notes (skills you likely have but didn't list)", ""]
    lines += [f"- {n}" for n in analysis.resume_presentation_notes] or ["_None identified._"]

    lines += ["", "## Other Resume Skills (not in top market list — informational only)", ""]
    lines += [f"- {s}" for s in analysis.resume_skills_not_in_market_top] or ["_None._"]

    return "\n".join(lines) + "\n"

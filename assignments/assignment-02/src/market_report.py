"""
Aggregate extracted JobPostings into a MarketAnalysis.

Skill frequency counts are computed deterministically in code (not by the
LLM — counting is exactly the kind of task an LLM is unreliable at and code
is reliable at). The LLM is then given those computed frequencies plus the
full posting list and asked only for the narrative synthesis (trends,
salary summary, culture expectations) that actually requires judgment.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import JobPosting, MarketAnalysis, SkillFrequency


def _normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def _top_skills(postings: list[JobPosting], field: str, top_n: int = 15) -> list[SkillFrequency]:
    counter: Counter[str] = Counter()
    display_names: dict[str, str] = {}
    for p in postings:
        for skill in getattr(p, field):
            key = _normalize_skill(skill)
            if not key:
                continue
            counter[key] += 1
            display_names.setdefault(key, skill.strip())

    total = len(postings) or 1
    ranked = counter.most_common(top_n)
    return [
        SkillFrequency(
            skill=display_names[key],
            count=count,
            percent_of_postings=round(100 * count / total, 1),
        )
        for key, count in ranked
    ]


def build_market_analysis(
    client: OpenAI,
    model: str,
    postings: list[JobPosting],
) -> MarketAnalysis:
    if not postings:
        raise ValueError("Cannot build market analysis from zero postings.")

    top_required = _top_skills(postings, "required_skills")
    top_preferred = _top_skills(postings, "preferred_skills")

    condensed = [
        {
            "job_title": p.job_title,
            "company": p.company_name,
            "location": p.location,
            "remote_status": p.remote_status,
            "experience": p.experience_level.model_dump(),
            "education": p.education_requirements,
            "salary": p.salary.model_dump(),
            "responsibilities": p.key_responsibilities,
            "culture_signals": p.company_research.culture_signals,
            "industry": p.company_research.industry,
        }
        for p in postings
    ]

    prompt = f"""Here is data from {len(postings)} job postings, plus pre-computed
skill frequency counts. Write the NARRATIVE parts of a market analysis:
typical_experience, typical_education, salary_summary, common_responsibilities,
notable_trends, and culture_and_industry_expectations.

Do not recompute skill frequencies yourself, they are provided separately and
already accurate. Base every claim only on the data given below — do not invent
statistics.

TOP REQUIRED SKILLS (pre-computed): {[s.model_dump() for s in top_required]}
TOP PREFERRED SKILLS (pre-computed): {[s.model_dump() for s in top_preferred]}

POSTINGS DATA:
{condensed}
"""

    log.debug(f"Aggregating market analysis across {len(postings)} postings")
    analysis = structured_completion(
        client=client,
        model=model,
        system_prompt=(
            "You are a labour-market analyst summarizing job posting data for a "
            "job seeker. Be specific and evidence-based; ground every claim in the "
            "data provided."
        ),
        user_prompt=prompt,
        schema=MarketAnalysis,
        schema_name="market_analysis",
    )
    analysis.postings_analyzed = len(postings)
    analysis.top_required_skills = top_required
    analysis.top_preferred_skills = top_preferred
    analysis.generated_at = dt.datetime.now().isoformat(timespec="seconds")
    return analysis


def render_market_report_md(analysis: MarketAnalysis, postings: list[JobPosting]) -> str:
    lines = [
        "# Job Market Analysis Report",
        "",
        f"*Generated: {analysis.generated_at}*  ",
        f"*Postings analyzed: {analysis.postings_analyzed}*",
        "",
        "## Top Required Skills",
        "",
        "| Skill | Postings | % |",
        "| :--- | ---: | ---: |",
    ]
    for s in analysis.top_required_skills:
        lines.append(f"| {s.skill} | {s.count} | {s.percent_of_postings}% |")

    lines += ["", "## Top Preferred Skills", "", "| Skill | Postings | % |", "| :--- | ---: | ---: |"]
    for s in analysis.top_preferred_skills:
        lines.append(f"| {s.skill} | {s.count} | {s.percent_of_postings}% |")

    lines += [
        "",
        "## Typical Experience",
        "",
        analysis.typical_experience or "_Not enough data._",
        "",
        "## Typical Education Requirements",
        "",
        analysis.typical_education or "_Not enough data._",
        "",
        "## Salary Summary",
        "",
        analysis.salary_summary or "_Not enough postings listed salary._",
        "",
        "## Common Responsibilities",
        "",
    ]
    lines += [f"- {r}" for r in analysis.common_responsibilities] or ["_None identified._"]

    lines += ["", "## Notable Trends", ""]
    lines += [f"- {t}" for t in analysis.notable_trends] or ["_None identified._"]

    lines += ["", "## Industry & Culture Expectations", ""]
    lines += [f"- {c}" for c in analysis.culture_and_industry_expectations] or ["_None identified._"]

    lines += ["", "## Postings Included", ""]
    for p in postings:
        lines.append(f"- **{p.job_title}** — {p.company_name} ({p.location or 'location not listed'})")

    return "\n".join(lines) + "\n"

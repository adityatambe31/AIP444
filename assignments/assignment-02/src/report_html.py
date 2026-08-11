"""Render Phase 3 reports as self-contained static HTML files (no CDN
dependency — these are local artifacts for grading/review, not a web app).

render_application_report_html() is the REQUIRED Phase 3 output: one new
posting -> reports/application-report.html with all five required sections,
legitimacy first (with a clear warning banner if the verdict is anything
other than likely_legitimate).

render_advisory_html() renders the bonus/extra batch tool's output (ranking
every existing Phase 1 posting by fit) — see src/bonus_batch_advisor.py.
"""

from __future__ import annotations

import html

from src.schemas import ApplicationAdvisory, ApplicationAdvisoryReport, ApplicationReport

_VERDICT_CLASS = {
    "likely_legitimate": "verdict-good",
    "uncertain": "verdict-warn",
    "suspicious": "verdict-bad",
}

_STYLE = """
body { font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; max-width: 960px;
       margin: 2rem auto; padding: 0 1rem; color: #1a1a2e; background: #fafafa; }
h1 { margin-bottom: 0.25rem; }
.meta { color: #666; margin-bottom: 2rem; }
.card { background: #fff; border: 1px solid #e2e2e8; border-radius: 10px; padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }
.card-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap;
             gap: 0.5rem; }
.card-head h2 { margin: 0; font-size: 1.15rem; }
.company { color: #555; font-weight: 500; }
.score { font-size: 1.4rem; font-weight: 700; }
.score-high { color: #1a8754; }
.score-mid { color: #b58900; }
.score-low { color: #c0392b; }
.badge { display: inline-block; padding: 0.15rem 0.6rem; border-radius: 999px; font-size: 0.78rem;
         font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }
.verdict-good { background: #e6f6ec; color: #1a8754; }
.verdict-warn { background: #fff6e0; color: #a06b00; }
.verdict-bad  { background: #fde8e6; color: #c0392b; }
.section-label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; color: #888;
                 margin: 0.9rem 0 0.3rem; }
.skill-tags span { display: inline-block; background: #f0f0f5; border-radius: 6px; padding: 0.15rem 0.5rem;
                    margin: 0.15rem 0.25rem 0.15rem 0; font-size: 0.85rem; }
.skill-tags.missing span { background: #fde8e6; color: #a03428; }
.rationale { font-size: 0.92rem; color: #333; }
.flags li { color: #a06b00; }
.empty { color: #999; font-style: italic; font-size: 0.9rem; }
"""


def _score_class(score: float) -> str:
    if score >= 70:
        return "score-high"
    if score >= 40:
        return "score-mid"
    return "score-low"


def _skill_tags(skills: list[str], missing: bool = False) -> str:
    if not skills:
        return '<p class="empty">None</p>'
    cls = "skill-tags missing" if missing else "skill-tags"
    tags = "".join(f"<span>{html.escape(s)}</span>" for s in skills)
    return f'<div class="{cls}">{tags}</div>'


def _advisory_card(a: ApplicationAdvisory) -> str:
    verdict_cls = _VERDICT_CLASS.get(a.legitimacy.verdict, "verdict-warn")
    score_cls = _score_class(a.fit.overall_score)
    flags_html = (
        "<ul class='flags'>" + "".join(f"<li>{html.escape(f)}</li>" for f in a.legitimacy.red_flags) + "</ul>"
        if a.legitimacy.red_flags
        else '<p class="empty">None found</p>'
    )
    domain_line = (
        f"{html.escape(a.legitimacy.domain)} · registrar: {html.escape(a.legitimacy.registrar or 'unknown')} "
        f"· age: {a.legitimacy.domain_age_days if a.legitimacy.domain_age_days is not None else 'unknown'} days"
        if a.legitimacy.domain
        else "Domain not determined"
    )

    return f"""
<div class="card">
  <div class="card-head">
    <h2>{html.escape(a.job_title)} <span class="company">— {html.escape(a.company_name)}</span></h2>
    <div class="score {score_cls}">{a.fit.overall_score:.0f}<span style="font-size:0.9rem;color:#888;">/100 fit</span></div>
  </div>
  <div>{html.escape(a.location or "Location not listed")} &nbsp;·&nbsp;
    <span class="badge {verdict_cls}">{html.escape(a.legitimacy.verdict.replace('_', ' '))}</span>
  </div>

  <p class="rationale">{html.escape(a.fit.rationale or "")}</p>
  {f'<p class="rationale">{html.escape(a.fit.experience_fit_note)}</p>' if a.fit.experience_fit_note else ""}

  <div class="section-label">Matched required skills</div>
  {_skill_tags(a.fit.matched_required_skills)}
  <div class="section-label">Missing required skills</div>
  {_skill_tags(a.fit.missing_required_skills, missing=True)}
  <div class="section-label">Matched preferred skills</div>
  {_skill_tags(a.fit.matched_preferred_skills)}
  <div class="section-label">Missing preferred skills</div>
  {_skill_tags(a.fit.missing_preferred_skills, missing=True)}

  <div class="section-label">Legitimacy check</div>
  <p class="rationale">{domain_line}</p>
  <p class="rationale">{html.escape(a.legitimacy.rationale or "")}</p>
  {flags_html}
</div>
"""


def render_advisory_html(report: ApplicationAdvisoryReport) -> str:
    cards = "\n".join(_advisory_card(a) for a in report.advisories)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Application Advisory Report</title>
<style>{_STYLE}</style>
</head>
<body>
  <h1>Application Advisory Report</h1>
  <div class="meta">
    Resume: {html.escape(report.resume_file or "unknown")} &nbsp;·&nbsp;
    {report.postings_evaluated} posting(s) evaluated &nbsp;·&nbsp;
    Generated {html.escape(report.generated_at or "")}
  </div>
  {cards if report.advisories else '<p class="empty">No postings evaluated.</p>'}
</body>
</html>
"""


# --------------------------------------------------------------------------
# REQUIRED Phase 3 output: single new posting -> full application report
# --------------------------------------------------------------------------

_APPLICATION_STYLE = _STYLE + """
.warning-banner { background: #fde8e6; border: 1px solid #f2b8b2; color: #7a2018;
                   border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1.5rem;
                   font-weight: 600; }
.ok-banner { background: #e6f6ec; border: 1px solid #b7e3c6; color: #1a5c38;
             border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1.5rem; font-weight: 600; }
.warn-banner { background: #fff6e0; border: 1px solid #f0dca0; color: #6b4e00;
               border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1.5rem; font-weight: 600; }
.section { background: #fff; border: 1px solid #e2e2e8; border-radius: 10px;
           padding: 1.5rem 1.75rem; margin-bottom: 1.5rem; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }
.section h2 { margin-top: 0; font-size: 1.2rem; }
.pill-row { display: flex; align-items: baseline; gap: 0.75rem; flex-wrap: wrap; margin-bottom: 0.75rem; }
.big-score { font-size: 2.2rem; font-weight: 800; }
.band-pill { display: inline-block; padding: 0.25rem 0.8rem; border-radius: 999px;
             font-size: 0.85rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; }
.recommendation { font-size: 1rem; margin: 0.5rem 0 1rem; }
.qa { border-left: 3px solid #e2e2e8; padding-left: 0.9rem; margin-bottom: 0.9rem; }
.qa .q { font-weight: 600; }
.qa .why { color: #666; font-size: 0.88rem; }
ul.plain { margin: 0.3rem 0; padding-left: 1.2rem; }
ul.plain li { margin-bottom: 0.3rem; }
.suggestion .area { font-weight: 600; color: #444; font-size: 0.85rem; text-transform: uppercase;
                     letter-spacing: 0.03em; }
"""

_BAND_SCORE_CLASS = {
    "strong_fit": "score-high",
    "good_fit": "score-high",
    "stretch": "score-mid",
    "growth_target": "score-low",
}

_VERDICT_BANNER_CLASS = {
    "likely_legitimate": "ok-banner",
    "uncertain": "warn-banner",
    "suspicious": "warning-banner",
}

_VERDICT_HEADLINE = {
    "likely_legitimate": "✅ This posting appears legitimate.",
    "uncertain": "⚠️ Legitimacy could not be fully verified.",
    "suspicious": "🚫 This posting shows signs of being fraudulent.",
}


def _legitimacy_section(l) -> str:  # noqa: E741 - short var, keeps lines readable below
    banner_cls = _VERDICT_BANNER_CLASS.get(l.verdict, "warn-banner")
    headline = _VERDICT_HEADLINE.get(l.verdict, "⚠️ Legitimacy verdict: " + l.verdict)
    domain_line = (
        f"{html.escape(l.domain)} · registrar: {html.escape(l.registrar or 'unknown')} "
        f"· registrant org: {html.escape(l.registrant_org or 'not disclosed')} "
        f"· country: {html.escape(l.country or 'unknown')} "
        f"· age: {l.domain_age_days if l.domain_age_days is not None else 'unknown'} days "
        f"(registered {html.escape(l.domain_created or 'unknown')})"
        if l.domain
        else "Domain not determined."
    )
    red = (
        "<ul class='plain flags'>" + "".join(f"<li>{html.escape(f)}</li>" for f in l.red_flags) + "</ul>"
        if l.red_flags
        else '<p class="empty">None found</p>'
    )
    green = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(f)}</li>" for f in l.green_flags) + "</ul>"
        if l.green_flags
        else '<p class="empty">None found</p>'
    )
    sources = (
        "<ul class='plain'>"
        + "".join(f'<li><a href="{html.escape(s)}">{html.escape(s)}</a></li>' for s in l.sources)
        + "</ul>"
        if l.sources
        else '<p class="empty">No sources recorded</p>'
    )
    research_note = (
        '<p class="empty">Research could not be completed for this run — treat this verdict '
        "as unverified.</p>"
        if l.research_failed
        else ""
    )
    return f"""
<div class="section">
  <h2>1. Legitimacy Assessment</h2>
  <div class="{banner_cls}">{headline}<br>{html.escape(l.recommendation or l.rationale or '')}</div>
  {research_note}
  <p class="rationale">{html.escape(l.rationale or '')}</p>
  <div class="section-label">Domain / registration (WHOIS via RDAP)</div>
  <p class="rationale">{domain_line}</p>
  <div class="section-label">Red flags</div>
  {red}
  <div class="section-label">Green flags</div>
  {green}
  <div class="section-label">Sources</div>
  {sources}
</div>
"""


def _fit_section(fit) -> str:
    score_cls = _BAND_SCORE_CLASS.get(fit.band, "score-mid")
    return f"""
<div class="section">
  <h2>2. Fit Assessment</h2>
  <div class="pill-row">
    <span class="big-score {score_cls}">{fit.overall_score:.0f}<span style="font-size:1rem;color:#888;">/100</span></span>
    <span class="badge band-pill {score_cls}">{html.escape(fit.band_label)}</span>
  </div>
  <p class="recommendation">{html.escape(fit.recommendation)}</p>
  <p class="rationale">{html.escape(fit.strengths_summary or '')}</p>
  <p class="rationale">{html.escape(fit.rationale or '')}</p>
  {f'<p class="rationale">{html.escape(fit.experience_fit_note)}</p>' if fit.experience_fit_note else ""}
  <div class="section-label">Matched required skills</div>
  {_skill_tags(fit.matched_required_skills)}
  <div class="section-label">Missing required skills</div>
  {_skill_tags(fit.missing_required_skills, missing=True)}
  <div class="section-label">Matched preferred skills</div>
  {_skill_tags(fit.matched_preferred_skills)}
  <div class="section-label">Missing preferred skills</div>
  {_skill_tags(fit.missing_preferred_skills, missing=True)}
</div>
"""


def _resume_adaptation_section(ra) -> str:
    items = "".join(
        f'<div class="suggestion"><div class="area">{html.escape(s.area)}</div>'
        f'<p class="rationale">{html.escape(s.suggestion)}</p></div>'
        for s in ra.suggestions
    ) or '<p class="empty">No suggestions generated.</p>'
    return f"""
<div class="section">
  <h2>3. Resume Adaptation</h2>
  <p class="rationale">{html.escape(ra.summary or '')}</p>
  {items}
</div>
"""


def _cover_letter_section(cl) -> str:
    points = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(p)}</li>" for p in cl.key_points_to_emphasize) + "</ul>"
        if cl.key_points_to_emphasize
        else '<p class="empty">None generated.</p>'
    )
    angles = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(a)}</li>" for a in cl.company_specific_angles) + "</ul>"
        if cl.company_specific_angles
        else '<p class="empty">No company-specific angles found in research.</p>'
    )
    return f"""
<div class="section">
  <h2>4. Cover Letter Guidance</h2>
  <div class="section-label">Key points to emphasize</div>
  {points}
  <div class="section-label">Addressing gaps</div>
  <p class="rationale">{html.escape(cl.how_to_address_gaps or 'No significant gaps to address.')}</p>
  <div class="section-label">Company-specific angles</div>
  {angles}
</div>
"""


def _interview_prep_section(ip) -> str:
    questions = "".join(
        f'<div class="qa"><div class="q">{html.escape(q.question)}</div>'
        + (f'<div class="why">{html.escape(q.why_likely)}</div>' if q.why_likely else "")
        + "</div>"
        for q in ip.likely_questions
    ) or '<p class="empty">No questions generated.</p>'
    skills = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(s)}</li>" for s in ip.skills_to_brush_up) + "</ul>"
        if ip.skills_to_brush_up
        else '<p class="empty">None flagged.</p>'
    )
    topics = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(t)}</li>" for t in ip.company_research_topics) + "</ul>"
        if ip.company_research_topics
        else '<p class="empty">None flagged.</p>'
    )
    talking = (
        "<ul class='plain'>" + "".join(f"<li>{html.escape(t)}</li>" for t in ip.talking_points) + "</ul>"
        if ip.talking_points
        else '<p class="empty">None generated.</p>'
    )
    return f"""
<div class="section">
  <h2>5. Interview Prep</h2>
  <div class="section-label">Likely questions</div>
  {questions}
  <div class="section-label">Skills to brush up on</div>
  {skills}
  <div class="section-label">Company research topics</div>
  {topics}
  <div class="section-label">Talking points</div>
  {talking}
</div>
"""


def render_application_report_html(report: ApplicationReport) -> str:
    """Render the REQUIRED Phase 3 output for one new posting: all five
    sections, legitimacy first, saved to reports/application-report.html."""
    body = "\n".join(
        [
            _legitimacy_section(report.legitimacy),
            _fit_section(report.fit),
            _resume_adaptation_section(report.resume_adaptation),
            _cover_letter_section(report.cover_letter_guidance),
            _interview_prep_section(report.interview_prep),
        ]
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Application Report — {html.escape(report.job_title)} @ {html.escape(report.company_name)}</title>
<style>{_APPLICATION_STYLE}</style>
</head>
<body>
  <h1>{html.escape(report.job_title)}</h1>
  <div class="meta">
    {html.escape(report.company_name)} &nbsp;·&nbsp; {html.escape(report.location or "Location not listed")}
    &nbsp;·&nbsp; Resume: {html.escape(report.resume_file or "unknown")}
    &nbsp;·&nbsp; Generated {html.escape(report.generated_at or "")}
  </div>
  {body}
</body>
</html>
"""

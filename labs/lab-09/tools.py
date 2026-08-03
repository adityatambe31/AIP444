"""
Tools for the Source Credibility Analyzer Agent.

Four tools, matching the lab spec:
  1. read_url            -> fetches a page as Markdown via the Jina Reader API
  2. web_search           -> searches the web via Tavily
  3. assess_credibility   -> "think tool": no side effects, just forces the
                             agent to fill out a structured rubric
  4. save_report          -> writes the final Markdown report to disk
"""

import os
from enum import Enum
from pathlib import Path

import requests
from agents import function_tool
from pydantic import BaseModel, Field
from tavily import TavilyClient

READ_URL_CHAR_LIMIT = 12_000
REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

_tavily_client: TavilyClient | None = None


def _get_tavily_client() -> TavilyClient:
    global _tavily_client
    if _tavily_client is None:
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise ValueError("TAVILY_API_KEY is not set. Add it to your .env file.")
        _tavily_client = TavilyClient(api_key=api_key)
    return _tavily_client


# ---------------------------------------------------------------------------
# Tool 1: read_url
# ---------------------------------------------------------------------------

@function_tool
def read_url(url: str) -> str:
    """Fetch a web page and return its content as Markdown text.

    Use this to read the source under evaluation, any "About"/author/editorial
    pages on the same domain, and any corroborating or contradicting articles
    you discover during your investigation.

    Args:
        url: The full URL to fetch, including the https:// scheme.
    """
    try:
        response = requests.get(f"https://r.jina.ai/{url}", timeout=20)
    except requests.exceptions.Timeout:
        return f"ERROR: Request to {url} timed out after 20 seconds. Try a different URL or move on."
    except requests.exceptions.RequestException as exc:
        return f"ERROR: Could not reach {url} ({exc.__class__.__name__}: {exc}). Try a different URL or move on."

    if response.status_code == 404:
        return f"ERROR: 404 Not Found for {url}. The page may have been removed or the URL is wrong."
    if response.status_code == 403:
        return f"ERROR: 403 Forbidden for {url}. The site is blocking automated access. Note this as a limitation and try searching for cached/alternate copies instead."
    if response.status_code == 429:
        return f"ERROR: 429 Rate Limited when fetching {url}. Wait and try a different tool call, or proceed without this page and note the gap."
    if response.status_code >= 400:
        return f"ERROR: HTTP {response.status_code} when fetching {url}. Proceed without this page and note the gap in your report."

    text = response.text
    if not text.strip():
        return f"ERROR: {url} returned an empty page. It may require JavaScript to render or may not exist."

    truncated = text[:READ_URL_CHAR_LIMIT]
    if len(text) > READ_URL_CHAR_LIMIT:
        truncated += "\n\n[...content truncated...]"
    return truncated


# ---------------------------------------------------------------------------
# Tool 2: web_search
# ---------------------------------------------------------------------------

@function_tool
def web_search(query: str) -> str:
    """Search the web and return a summary of relevant results.

    Use this to investigate an author's name and credentials, a publication's
    reputation and editorial standards, whether other credible sources report
    the same claims (corroboration), whether any source contradicts the
    claims, and to locate primary sources referenced in the article.

    Args:
        query: The search query. Be specific (e.g. include the author's full
            name in quotes, or the publication name plus "editorial policy").
    """
    try:
        client = _get_tavily_client()
        results = client.search(query=query, max_results=5, include_answer=True)
    except Exception as exc:
        return f"ERROR: Web search failed for query '{query}' ({exc.__class__.__name__}: {exc}). Try rephrasing the query, or proceed and note this gap in your final report."

    lines = []
    answer = results.get("answer")
    if answer:
        lines.append(f"Quick answer: {answer}\n")

    hits = results.get("results", [])
    if not hits:
        return f"No search results found for '{query}'. Try a different or broader query."

    for i, hit in enumerate(hits, start=1):
        lines.append(
            f"{i}. {hit.get('title', 'Untitled')}\n"
            f"   URL: {hit.get('url', 'N/A')}\n"
            f"   {hit.get('content', '')[:500]}"
        )
    return "\n\n".join(lines)


# ---------------------------------------------------------------------------
# Tool 3: assess_credibility (the "think tool")
# ---------------------------------------------------------------------------

class SourceType(str, Enum):
    PEER_REVIEWED_JOURNAL = "peer_reviewed_journal"
    NEWS_ORGANIZATION = "news_organization"
    GOVERNMENT_AGENCY = "government_agency"
    NONPROFIT_ORGANIZATION = "nonprofit_organization"
    CORPORATE_BLOG = "corporate_blog"
    PERSONAL_BLOG = "personal_blog"
    SOCIAL_MEDIA = "social_media"
    WIKI = "wiki"
    UNKNOWN = "unknown"


class EditorialProcess(str, Enum):
    PEER_REVIEWED = "peer_reviewed"
    EDITOR_REVIEWED = "editor_reviewed"
    SELF_PUBLISHED = "self_published"
    UNKNOWN = "unknown"


class PrimaryVsSecondary(str, Enum):
    PRIMARY_SOURCE = "primary_source"
    SECONDARY_SOURCE = "secondary_source"
    TERTIARY_SOURCE = "tertiary_source"


class OverallCredibility(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"


class AuthorAssessment(BaseModel):
    name: str = Field(
        description='Author name as found. If unknown after investigation, write '
        '"Unknown" and explain in credibility_assessment what you checked '
        "(About page, byline, search for the article title) and why it failed."
    )
    credentials: str = Field(
        description="The author's qualifications, affiliations, and relevant expertise, "
        "based on what you actually found while searching. If you found nothing, "
        "describe exactly what you searched for."
    )
    credibility_assessment: str = Field(
        description="Your assessment of whether this author is credible to write on this "
        "topic. If authorship is unknown, explain how that absence affects your "
        "overall judgment (anonymous/unattributed content is inherently harder to verify)."
    )


class PublicationAssessment(BaseModel):
    name: str = Field(
        description="Publication or website name. If it isn't a recognized outlet, "
        "use the domain name instead."
    )
    reputation: str = Field(
        description="What your research (web searches, About page, editorial policy page) "
        "revealed about this publication's track record and standing. If nothing "
        "could be found, describe what you searched for and say so explicitly."
    )
    editorial_process: EditorialProcess = Field(
        description="The type of editorial oversight this publication appears to have."
    )


class ContentAnalysis(BaseModel):
    claims_supported_by_evidence: bool = Field(
        description="Are the article's main claims backed by data, citations, or primary sources?"
    )
    sources_cited: bool = Field(
        description="Does the article cite its sources (links, footnotes, named references)?"
    )
    corroborated_by_other_sources: bool = Field(
        description="Did your web searches turn up other credible sources reporting the same claims?"
    )
    contradicted_by_other_sources: bool = Field(
        description="Did your web searches turn up credible sources that contradict the claims? "
        "Note: this is different from simply finding no corroboration."
    )
    primary_vs_secondary: PrimaryVsSecondary = Field(
        description="Whether this source is reporting firsthand (primary), reporting on "
        "someone else's firsthand account (secondary), or summarizing/aggregating "
        "secondary sources (tertiary)."
    )
    funding_or_sponsorship: str = Field(
        description="What you found, if anything, about who funds this publication or the "
        "underlying research. If you found nothing, say what you searched for."
    )
    date_published: str = Field(
        description="The publication date as stated on the page, or 'Unknown' if not found. "
        "Note whether the information is still current or has been superseded."
    )


class CredibilityEvaluation(BaseModel):
    """The full structured credibility rubric. Every field must be grounded in
    evidence you actually gathered via read_url and web_search -- never guessed
    or fabricated."""

    source_url: str = Field(description="The URL being evaluated.")
    source_type: SourceType
    author: AuthorAssessment
    publication: PublicationAssessment
    content_analysis: ContentAnalysis
    transparency_score: int = Field(
        ge=1,
        le=5,
        description="1-5 rating of how transparent the source is about authorship, "
        "methods, and funding. 1 = fully opaque/anonymous, 5 = fully transparent.",
    )
    overall_credibility: OverallCredibility
    reasoning: str = Field(
        description="Your overall credibility rationale, citing specific evidence you "
        "gathered (author findings, publication findings, corroboration results, "
        "bias indicators). This is the paragraph a reader should trust most."
    )


@function_tool
def assess_credibility(evaluation: CredibilityEvaluation) -> dict:
    """Record your structured credibility assessment. This tool has no side effects --
    it does not save anything or call any external service. Its purpose is to force you
    to organize everything you've learned into a complete, evidence-based rubric BEFORE
    you write the final report. Every field must reflect real findings from read_url and
    web_search calls you already made. If you don't know something, say so explicitly in
    the relevant field instead of guessing. Call this exactly once, after your
    investigation is complete and before calling save_report.
    """
    return {
        "status": "evaluation_recorded",
        "evaluation": evaluation.model_dump(),
    }


# ---------------------------------------------------------------------------
# Tool 4: save_report
# ---------------------------------------------------------------------------

@function_tool
def save_report(filename: str, content: str) -> str:
    """Save the final Markdown credibility report to disk.

    Args:
        filename: File name to save as, e.g. 'reuters-climate-article.md'. Should
            not include directory paths -- it will be saved into the reports/ folder.
        content: The full Markdown content of the credibility report.
    """
    safe_name = Path(filename).name
    if not safe_name.endswith(".md"):
        safe_name += ".md"

    path = REPORTS_DIR / safe_name
    path.write_text(content, encoding="utf-8")
    return f"Report saved to reports/{safe_name}"

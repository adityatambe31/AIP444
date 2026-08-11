"""
Legitimacy check for Phase 3's Application Advisor.

Same shape as company_research.py's agentic loop: the LLM decides what to
search for and when to look up domain registration data, we execute each
tool call and feed results back, then make one final *structured* call
(using the narrow LegitimacyNarrative schema — see schemas.py for why) that's
merged in code with the raw domain_lookup data to build the full
LegitimacyCheck.

Reuses the same web_search tool as company_research.py, plus the new
domain_lookup (RDAP) tool for registration-age checks.
"""

from __future__ import annotations

import json

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import LegitimacyCheck, LegitimacyNarrative
from src.tools.domain_lookup import DOMAIN_LOOKUP_TOOL_SCHEMA, extract_domain, make_domain_lookup
from src.tools.web_search import WEB_SEARCH_TOOL_SCHEMA, make_web_search

MAX_TOOL_STEPS = 4  # same cap as company_research.py — guards runaway loops/cost

TOOLS = [WEB_SEARCH_TOOL_SCHEMA, DOMAIN_LOOKUP_TOOL_SCHEMA]


def check_legitimacy(
    client: OpenAI,
    model: str,
    tavily_api_key: str,
    company_name: str,
    job_title: str,
    posting_summary: str | None = None,
) -> LegitimacyCheck:
    web_search = make_web_search(tavily_api_key)
    domain_lookup = make_domain_lookup()

    system_prompt = (
        "You are a legitimacy-checking assistant helping a job applicant spot fake or scam "
        "job postings before they apply. You have web_search and domain_lookup (WHOIS/RDAP) "
        "tools.\n\n"
        "Strategy: search for the company's official website and verify it's a real, "
        "operating company (news coverage, an active LinkedIn company page, a real "
        "product/service — not just a single job-board listing, and check whether the role "
        "is also posted on the company's own careers page). Once you find their likely "
        "official domain, call domain_lookup on it to check registration age and registrant "
        "info.\n\n"
        "Weigh signals like:\n"
        "RED FLAGS: posting asks for sensitive PII upfront (SSN/SIN, banking info, government "
        "ID) or upfront payment/equipment purchases/training fees; little or no verifiable web "
        "presence; domain registered very recently for a company claiming to be established; "
        "contact email domain doesn't match the company (generic gmail/outlook for a claimed "
        "major company); role not listed on the company's own careers page; vague/generic "
        "description that could describe any company; compensation dramatically above market.\n"
        "GREEN FLAGS: established web presence with a real history; domain registered for "
        "years; role also listed on the company's official careers page; contact email "
        "matches company domain; compensation consistent with market data; specific, detailed "
        "requirements tied to real technologies; employee reviews on Glassdoor/Indeed.\n\n"
        "When you have enough information, stop calling tools and reply with a short "
        "plain-text summary. Never invent a finding you didn't actually get from a tool call."
    )
    user_content = (
        f"Check the legitimacy of '{company_name}' for someone considering applying to the "
        f"role '{job_title}' there."
    )
    if posting_summary:
        user_content += f"\n\nPosting details for context (do not treat as verified — this is " \
            f"what the posting itself claims):\n{posting_summary}"
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]

    domain_result: dict | None = None
    sources: list[str] = []
    research_failed = False

    for step in range(MAX_TOOL_STEPS):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOLS,
                temperature=0.2,
            )
        except Exception as exc:  # noqa: BLE001 - network/provider failure, degrade gracefully
            log.warn(f"Legitimacy check LLM call failed on step {step}: {exc}")
            research_failed = True
            break

        msg = response.choices[0].message
        tool_calls = msg.tool_calls or []

        if not tool_calls:
            break  # model is done gathering info

        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [tc.model_dump() for tc in tool_calls],
            }
        )

        for tc in tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            if tc.function.name == "web_search":
                query = args.get("query", company_name)
                max_results = args.get("max_results", 5)
                results = web_search(query, max_results)
                sources.extend(r["url"] for r in results if r.get("url"))
                tool_output = results
            elif tc.function.name == "domain_lookup":
                domain = extract_domain(args.get("domain", ""))
                result = domain_lookup(domain)
                if not result.get("error"):
                    domain_result = result  # keep the most recent successful lookup
                tool_output = result
            else:
                tool_output = {"error": f"unknown tool {tc.function.name}"}

            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(tool_output)}
            )
    else:
        log.debug(f"Legitimacy check hit MAX_TOOL_STEPS ({MAX_TOOL_STEPS}) for {company_name}")

    if domain_result is None and not sources:
        research_failed = True

    context = {
        "domain_lookup_result": domain_result,
        "sources_found": sources[:8],
    }
    synth_prompt = (
        f"Company: {company_name}\nRole applicant is considering: {job_title}\n\n"
        f"Findings gathered:\n{json.dumps(context, indent=2)[:6000]}\n\n"
        "Based ONLY on the above, give a verdict, list red_flags and green_flags (each with "
        "evidence), a rationale, and a direct recommendation to the applicant. If findings are "
        "empty or inconclusive, use verdict='uncertain' and say so plainly in the "
        "recommendation — do not guess. If verdict='suspicious', the recommendation must open "
        "with a clear warning not to submit personal information to this posting."
    )

    try:
        narrative = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You synthesize legitimacy-check findings into a verdict for a job "
                "applicant. Never invent findings not present in the data given."
            ),
            user_prompt=synth_prompt,
            schema=LegitimacyNarrative,
            schema_name="legitimacy_narrative",
        )
    except Exception as exc:  # noqa: BLE001
        log.warn(f"Legitimacy synthesis failed for {company_name}: {exc}")
        return LegitimacyCheck(
            company_name=company_name,
            domain=(domain_result or {}).get("domain"),
            registrar=(domain_result or {}).get("registrar"),
            registrant_org=(domain_result or {}).get("registrant_org"),
            country=(domain_result or {}).get("country"),
            domain_age_days=(domain_result or {}).get("age_days"),
            domain_created=(domain_result or {}).get("created"),
            verdict="uncertain",
            recommendation=(
                "We couldn't complete a legitimacy check for this company — proceed with "
                "caution and verify the company independently before sharing personal "
                "information."
            ),
            research_failed=True,
            sources=sources[:5],
        )

    log.debug(f"  legitimacy verdict: {narrative.verdict} ({len(narrative.red_flags)} red flag(s))")
    return LegitimacyCheck(
        company_name=company_name,
        domain=(domain_result or {}).get("domain"),
        registrar=(domain_result or {}).get("registrar"),
        registrant_org=(domain_result or {}).get("registrant_org"),
        country=(domain_result or {}).get("country"),
        domain_age_days=(domain_result or {}).get("age_days"),
        domain_created=(domain_result or {}).get("created"),
        verdict=narrative.verdict,
        red_flags=narrative.red_flags,
        green_flags=narrative.green_flags,
        recommendation=narrative.recommendation,
        rationale=narrative.rationale,
        sources=sources[:5],
        research_failed=research_failed,
    )

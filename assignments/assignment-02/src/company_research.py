"""
Company research step for Phase 1 (also reused by Phase 3's fit/legitimacy
context building).

Design: a bounded agentic loop. The LLM sees the job posting and decides
what to search for using the web_search tool; we execute each call and feed
results back; after it stops requesting searches (or we hit the step limit),
we make one final *structured* call that synthesizes everything gathered
into a CompanyResearch object. Splitting "tool use" from "final structured
JSON" this way keeps this reliable across the mix of OpenRouter providers,
some of which don't support tool_choice + strict json_schema in one call.
"""

from __future__ import annotations

import json

from openai import OpenAI

from src import logging_utils as log
from src.llm import structured_completion
from src.schemas import CompanyResearch
from src.tools.web_search import WEB_SEARCH_TOOL_SCHEMA, make_web_search

MAX_TOOL_STEPS = 4  # hard cap: guards against runaway agentic loops / cost


def research_company(
    client: OpenAI,
    model: str,
    tavily_api_key: str,
    company_name: str,
    job_title: str,
) -> CompanyResearch:
    web_search = make_web_search(tavily_api_key)

    system_prompt = (
        "You are a research assistant helping a job applicant understand a company "
        "before they apply. You have a web_search tool. Decide what to search for "
        "(company size, industry, recent news like layoffs/funding, culture signals "
        "from reviews or blogs). Call web_search as needed (a few focused queries "
        "beats one vague one). When you have enough information, stop calling tools "
        "and simply reply with a short plain-text summary of what you found."
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": f"Research the company '{company_name}' for someone applying to "
            f"the role '{job_title}'.",
        },
    ]

    gathered_results: list[dict] = []
    sources: list[str] = []
    research_failed = False

    for step in range(MAX_TOOL_STEPS):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=[WEB_SEARCH_TOOL_SCHEMA],
                temperature=0.2,
            )
        except Exception as exc:  # noqa: BLE001 - network/provider failure, degrade gracefully
            log.warn(f"Company research LLM call failed on step {step}: {exc}")
            research_failed = True
            break

        msg = response.choices[0].message
        tool_calls = msg.tool_calls or []

        if not tool_calls:
            # Model is done searching.
            break

        messages.append(
            {"role": "assistant", "content": msg.content or "", "tool_calls": [
                tc.model_dump() for tc in tool_calls
            ]}
        )

        for tc in tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            query = args.get("query", company_name)
            max_results = args.get("max_results", 5)
            results = web_search(query, max_results)
            gathered_results.append({"query": query, "results": results})
            sources.extend(r["url"] for r in results if r.get("url"))

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(results),
                }
            )
    else:
        log.debug(f"Company research hit MAX_TOOL_STEPS ({MAX_TOOL_STEPS}) for {company_name}")

    if not gathered_results:
        research_failed = True

    # Final structured synthesis from whatever was gathered.
    findings_text = json.dumps(gathered_results, indent=2)[:8000]  # cap prompt size / cost
    synth_prompt = (
        f"Company: {company_name}\nRole applicant is considering: {job_title}\n\n"
        f"Raw search results gathered:\n{findings_text}\n\n"
        "Synthesize these into a CompanyResearch object. If results are empty or "
        "unhelpful, set research_failed=true and leave fields null/empty rather than "
        "guessing. Only include sources that were actually in the search results above."
    )

    try:
        research = structured_completion(
            client=client,
            model=model,
            system_prompt=(
                "You synthesize raw web search results into a structured company "
                "research summary for a job applicant. Never invent facts not present "
                "in the search results."
            ),
            user_prompt=synth_prompt,
            schema=CompanyResearch,
            schema_name="company_research",
        )
    except Exception as exc:  # noqa: BLE001
        log.warn(f"Company research synthesis failed for {company_name}: {exc}")
        return CompanyResearch(research_failed=True, sources=sources[:5])

    if research_failed:
        research.research_failed = True
    if not research.sources:
        research.sources = sources[:5]
    return research

"""
Web search tool backed by the Tavily Search API.

Used two ways in this project:
1. Directly, e.g. by the company-research step in Phase 1.
2. As an LLM-callable "tool" (OpenAI-style function schema below), e.g. by
   the Phase 3 legitimacy agent, which decides for itself what to search for.
"""

from __future__ import annotations

from typing import Optional

from tavily import TavilyClient

from src import logging_utils as log

# OpenAI/OpenRouter-style tool definition, for agentic tool-calling loops.
WEB_SEARCH_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Search the web for current information (company info, news, reviews, "
            "culture signals, general facts). Returns a list of results with "
            "title, url, and a text snippet."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Max results to return (default 5, max 10).",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}


class WebSearchError(RuntimeError):
    pass


def make_web_search(tavily_api_key: str):
    """Returns a `web_search(query, max_results)` function bound to a Tavily client."""
    client = TavilyClient(api_key=tavily_api_key)

    def web_search(query: str, max_results: int = 5) -> list[dict]:
        max_results = max(1, min(max_results, 10))
        log.debug(f"Tool call: web_search({query!r}, max_results={max_results})")
        try:
            result = client.search(
                query=query,
                max_results=max_results,
                search_depth="basic",
            )
        except Exception as exc:  # noqa: BLE001 - network/API failures degrade gracefully
            log.warn(f"web_search failed for query {query!r}: {exc}")
            return []

        hits = [
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": item.get("content", ""),
            }
            for item in result.get("results", [])
        ]
        top = hits[0]["url"] if hits else "no results"
        log.debug(f"Search returned {len(hits)} results, top: {top}")
        return hits

    return web_search

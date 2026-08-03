"""
Custom ModelProvider that routes the OpenAI Agents SDK through OpenRouter.

The OpenAI Agents SDK talks to models using the OpenAI Chat Completions /
Responses wire format. OpenRouter exposes an OpenAI-compatible
`/chat/completions` endpoint, so we just need to point an `AsyncOpenAI`
client at OpenRouter's base URL and hand it to `OpenAIChatCompletionsModel`.

This follows the pattern shown in the SDK's own
`examples/model_providers/custom_example_provider.py`.
"""

import os

from agents import Model, ModelProvider, OpenAIChatCompletionsModel
from openai import AsyncOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Default model used if the caller doesn't specify one. This can be swapped
# for any model OpenRouter hosts with strong tool-calling support.
DEFAULT_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-haiku-4.5")


class OpenRouterModelProvider(ModelProvider):
    """Routes every model lookup to OpenRouter via an OpenAI-compatible client."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENROUTER_API_KEY is not set. Add it to your .env file."
            )

        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=OPENROUTER_BASE_URL,
            # OpenRouter uses these headers for attribution / leaderboard ranking.
            # They're optional, but good practice.
            default_headers={
                "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "https://adityatambe.ca"),
                "X-Title": os.getenv("OPENROUTER_APP_NAME", "Source Credibility Analyzer Agent"),
            },
        )
        self._default_model = default_model or DEFAULT_MODEL

    def get_model(self, model_name: str | None) -> Model:
        return OpenAIChatCompletionsModel(
            model=model_name or self._default_model,
            openai_client=self._client,
        )


def build_run_config():
    """Convenience helper: returns a RunConfig wired to the OpenRouter provider."""
    from agents import RunConfig

    return RunConfig(model_provider=OpenRouterModelProvider())

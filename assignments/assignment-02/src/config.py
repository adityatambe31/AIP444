"""
Central configuration for the Job Search Assistant.

Loads environment variables from .env, validates that required secrets are
present, and builds a single shared OpenRouter client (OpenRouter exposes an
OpenAI-compatible /chat/completions API, so we reuse the `openai` SDK pointed
at OpenRouter's base URL rather than pulling in a separate SDK).
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class ConfigError(RuntimeError):
    """Raised when required configuration is missing."""


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str
    tavily_api_key: str
    extraction_model: str
    reasoning_model: str
    site_url: str
    app_name: str
    log_level: str


def load_settings() -> Settings:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    tavily_key = os.getenv("TAVILY_API_KEY", "").strip()

    missing = []
    if not api_key:
        missing.append("OPENROUTER_API_KEY")
    if not tavily_key:
        missing.append("TAVILY_API_KEY")

    if missing:
        raise ConfigError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill these in."
        )

    return Settings(
        openrouter_api_key=api_key,
        tavily_api_key=tavily_key,
        extraction_model=os.getenv(
            "OPENROUTER_EXTRACTION_MODEL", "google/gemini-2.0-flash-001"
        ),
        reasoning_model=os.getenv(
            "OPENROUTER_REASONING_MODEL", "anthropic/claude-3.7-sonnet"
        ),
        site_url=os.getenv("OPENROUTER_SITE_URL", "https://example.com"),
        app_name=os.getenv("OPENROUTER_APP_NAME", "ai-job-search-assistant"),
        log_level=os.getenv("LOG_LEVEL", "info"),
    )


def get_client(settings: Settings) -> OpenAI:
    """Build an OpenAI-SDK client pointed at OpenRouter."""
    return OpenAI(
        base_url=OPENROUTER_BASE_URL,
        api_key=settings.openrouter_api_key,
        default_headers={
            "HTTP-Referer": settings.site_url,
            "X-Title": settings.app_name,
        },
    )


def fail(message: str) -> None:
    """Print a user-facing error and exit non-zero. Never crash with a raw traceback."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)

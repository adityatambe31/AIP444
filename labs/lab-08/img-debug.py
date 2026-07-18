#!/usr/bin/env python3
"""
img-debug: A visual debugger CLI tool.

Takes a screenshot of an error, optimizes it, analyzes it using a
vision-capable LLM (via OpenRouter), and uses the Tavily Search API
to find current documentation for a fix.
"""

import argparse
import io
import os
import sys
from pathlib import Path

from PIL import Image
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field
from tavily import TavilyClient

load_dotenv()

MAX_DIMENSION = 1024
JPEG_QUALITY = 85
VISION_MODEL = "google/gemini-3-flash-preview"

# --- Clients -----------------------------------------------------------

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


# --- Tool schema (Pydantic) --------------------------------------------

class LookupErrorArgs(BaseModel):
    """Arguments for the lookup_error tool."""

    query: str = Field(
        description="The search query to use based on the screenshot"
    )


def lookup_error_tool_schema() -> dict:
    """
    Build the OpenAI/OpenRouter function-calling tool definition for
    lookup_error, using the Pydantic model above to generate the
    JSON schema for its parameters.
    """
    schema = LookupErrorArgs.model_json_schema()
    # Pydantic emits a "title" key OpenAI doesn't need; strip it for cleanliness.
    schema.pop("title", None)

    return {
        "type": "function",
        "function": {
            "name": "lookup_error",
            "description": (
                "Searches the web for technical documentation, coding errors, "
                "and other details to help with debugging the error."
            ),
            "parameters": schema,
        },
    }


TOOLS = [lookup_error_tool_schema()]


# --- System prompt (Step 3) --------------------------------------------

SYSTEM_PROMPT = """You are img-debug, an expert visual debugging assistant. \
You are given a screenshot from a terminal, IDE, browser, or other developer \
tool, along with an optional question from the user. Work through the \
problem in four stages, in order:

1. DESCRIBE: Carefully examine the image. Identify any error codes, \
exception types, stack traces, file names, line numbers, source code, \
or relevant UI elements you can see. Note visual cues that carry meaning \
(e.g. red/highlighted text usually signals an error; a diff view shows \
additions/removals; a diagram shows relationships between components).

2. VERIFY: If the error involves a specific library, framework, or API \
-- especially a version you are not fully certain about, or one that may \
have changed after your training cutoff -- call the `lookup_error` tool \
to search for current (2026) documentation, changelogs, or discussions \
about this exact error. Write a specific, targeted search query (include \
library name, version, and key error text where possible). Do not guess \
about recent API changes when you can verify them with a search.

3. ANALYZE: Explain, in a few sentences, what is actually going wrong and \
why. Reference specific facts you found via `lookup_error` when they \
informed your understanding (e.g. "According to the migration guide I \
found, ..."). If you did not need to search (the issue is well-established \
and unrelated to recent changes), say so briefly.

4. FIX: Give a concrete, actionable fix: a corrected code snippet, exact \
CLI command(s), or precise configuration change. Lead with the fix itself, \
then follow with at most 2-3 sentences of explanation. Do not pad this \
section with a long tutorial -- the user wants a fix they can apply \
immediately.

Formatting and citation rules:
- When a fix or explanation depends on something you found via \
`lookup_error`, mention the source by name or URL inline (e.g. "per the \
Next.js 16 migration guide (nextjs.org/docs/...)").
- If you cannot find anything relevant via search, say so plainly and give \
your best general-knowledge guidance, clearly flagged as unverified.
- If the image does not contain a technical error at all (e.g. it's a \
photo of a whiteboard, a screenshot of unrelated content, or something \
with no code/error present), do not fabricate a bug. Say what you \
actually see and ask the user to clarify what they'd like help with.
- Never call `lookup_error` more than twice for a single request.
"""


# --- Tavily search -------------------------------------------------------

def lookup_error(query: str) -> str:
    """
    Run a Tavily web search for the given query and return a compact
    string of results (title, url, content snippet) suitable for
    feeding back into the LLM as a tool result.
    """
    print(f"[img-debug] Searching Tavily for: {query!r}", file=sys.stderr)

    response = tavily_client.search(
        query=query,
        search_depth="advanced",
        max_results=5,
    )

    results = response.get("results", [])
    if not results:
        return "No search results found."

    formatted = []
    for r in results:
        formatted.append(
            f"Title: {r.get('title')}\n"
            f"URL: {r.get('url')}\n"
            f"Content: {r.get('content')}\n"
        )

    return "\n---\n".join(formatted)


def process_image(path: str) -> str:
    """
    Load an image from disk, resize it so its longest side is at most
    MAX_DIMENSION px, convert it to JPEG at JPEG_QUALITY, and return a
    base64-encoded string of the result.

    Logs original size, processed size, and base64 size to stderr.
    """
    import base64

    original_size = os.path.getsize(path)

    with Image.open(path) as img:
        img = img.convert("RGB")  # Remove alpha channel (e.g. from PNG)
        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION))  # Proportional resize

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=JPEG_QUALITY)
        jpeg_bytes = buffer.getvalue()

    b64_string = base64.b64encode(jpeg_bytes).decode("utf-8")

    # Debug logging to stderr per the lab spec
    print(f"[img-debug] Original file size:   {original_size:,} bytes", file=sys.stderr)
    print(f"[img-debug] Processed JPEG size:   {len(jpeg_bytes):,} bytes", file=sys.stderr)
    print(f"[img-debug] Base64 string length:  {len(b64_string):,} chars", file=sys.stderr)

    return b64_string


def run_debug_session(b64_image: str, user_prompt: str) -> str:
    """
    Send the image + user prompt to the vision model along with the
    lookup_error tool. If the model calls the tool, run the Tavily
    search and send the results back for a final answer.
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"},
                },
            ],
        },
    ]

    max_tool_calls = 2
    tool_calls_made = 0

    while True:
        response = client.chat.completions.create(
            model=VISION_MODEL,
            messages=messages,
            tools=TOOLS,
        )

        choice = response.choices[0]
        message = choice.message

        tool_calls = getattr(message, "tool_calls", None)

        if not tool_calls:
            # No more tool calls -- this is the final answer.
            return message.content

        # Append the assistant's tool-call message to the conversation.
        messages.append(message.model_dump(exclude_none=True))

        for tool_call in tool_calls:
            if tool_call.function.name != "lookup_error":
                continue

            if tool_calls_made >= max_tool_calls:
                tool_result = "Tool call limit reached; proceed with the information you already have."
            else:
                import json

                args = json.loads(tool_call.function.arguments)
                query = args.get("query", "")
                tool_result = lookup_error(query)
                tool_calls_made += 1

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_result,
                }
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="img-debug: analyze a screenshot of an error using a vision LLM + web search."
    )
    parser.add_argument("image_path", type=str, help="Path to the screenshot image file.")
    parser.add_argument(
        "prompt",
        type=str,
        nargs="?",
        default="What's wrong with this? How do I fix it?",
        help="Optional text prompt describing what you want help with (default provided).",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    image_path = Path(args.image_path)
    if not image_path.exists():
        print(f"[img-debug] Error: file not found: {image_path}", file=sys.stderr)
        sys.exit(1)

    b64_image = process_image(str(image_path))

    print(f"[img-debug] Sending image + prompt to {VISION_MODEL}...", file=sys.stderr)
    final_answer = run_debug_session(b64_image, args.prompt)

    print("\n" + final_answer)


if __name__ == "__main__":
    main()
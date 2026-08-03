"""
Source Credibility Analyzer Agent.

Usage:
    python agent.py "<url-to-evaluate>"

Set OPENROUTER_API_KEY and TAVILY_API_KEY in a .env file before running
(see .env.example).
"""

import asyncio
import sys

from agents import Agent, Runner, RunConfig, ItemHelpers
from dotenv import load_dotenv

from model_provider import OpenRouterModelProvider, DEFAULT_MODEL
from prompts import SYSTEM_PROMPT
from tools import assess_credibility, read_url, save_report, web_search

load_dotenv()

MAX_TURNS = 20


def build_agent() -> Agent:
    return Agent(
        name="Source Credibility Analyzer",
        instructions=SYSTEM_PROMPT,
        model=DEFAULT_MODEL,
        tools=[read_url, web_search, assess_credibility, save_report],
    )


def print_trace(result) -> None:
    """Print every step the agent took: tool calls, tool results, and messages."""
    print("\n" + "=" * 80)
    print("AGENT TRACE")
    print("=" * 80)

    for i, item in enumerate(result.new_items, start=1):
        item_type = item.type

        if item_type == "tool_call_item":
            raw = item.raw_item
            tool_name = getattr(raw, "name", "unknown_tool")
            tool_args = getattr(raw, "arguments", "")
            print(f"\n[{i}] TOOL CALL -> {tool_name}")
            print(f"    args: {tool_args[:500]}")

        elif item_type == "tool_call_output_item":
            output = item.output
            output_str = str(output)
            print(f"\n[{i}] TOOL RESULT")
            print(f"    {output_str[:800]}")

        elif item_type == "message_output_item":
            text = ItemHelpers.text_message_output(item)
            print(f"\n[{i}] ASSISTANT MESSAGE")
            print(f"    {text[:800]}")

        elif item_type == "reasoning_item":
            print(f"\n[{i}] REASONING")

        else:
            print(f"\n[{i}] {item_type}")

    print("\n" + "=" * 80)
    print(f"Total steps: {len(result.new_items)}")
    print("=" * 80)


async def main(url: str) -> None:
    agent = build_agent()
    run_config = RunConfig(model_provider=OpenRouterModelProvider())

    print(f"Evaluating credibility of: {url}\n")

    result = await Runner.run(
        agent,
        f"Evaluate the credibility of this source: {url}",
        max_turns=MAX_TURNS,
        run_config=run_config,
    )

    print_trace(result)

    print("\nFINAL OUTPUT\n" + "-" * 80)
    print(result.final_output)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python agent.py <url-to-evaluate>")
        sys.exit(1)

    asyncio.run(main(sys.argv[1]))

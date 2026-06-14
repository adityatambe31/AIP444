import os
import sys
import json
import requests
from urllib.parse import urlparse
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
from tools import read_github_files

# ============================================================
FULL_NAME = "Aditya Tambe"
STUDENT_ID = "171969223"
# ============================================================

run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

print(f"pr-advice: Developed by {FULL_NAME} - {STUDENT_ID}")
print(f"Run Date: {run_date}")
print("--------------------------------------------------------------")

DIFF_MAX_CHARS = 95_000
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

MODELS = [
    "openai/gpt-4o",
    "openai/gpt-4o-mini",
    "google/gemini-2.5-flash-lite",
    "meta-llama/llama-3.3-70b-instruct",
]

load_dotenv(find_dotenv())
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not OPENROUTER_API_KEY:
    print("❌ Error: OPENROUTER_API_KEY not found in environment or .env file")
    sys.exit(1)

print("✅ API Key loaded successfully")

# Tool definition — tells the LLM what the read_github_files function does
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_github_files",
            "description": (
                "Fetches the full content of one or more files from a GitHub repository. "
                "Use this tool ONLY when the diff alone is not enough to understand a change — "
                "for example, when you need to see the full context of a function that was modified, "
                "understand how a class is defined, or check the full content of a config file. "
                "Do NOT fetch files unnecessarily. Only fetch files you are confident exist in the repo "
                "and that will genuinely help your analysis. Prefer fetching 1-2 files maximum."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "files": {
                        "type": "array",
                        "description": "Array of GitHub file objects to fetch.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "owner": {
                                    "type": "string",
                                    "description": "GitHub username or organization (e.g., 'microsoft')"
                                },
                                "repo": {
                                    "type": "string",
                                    "description": "Repository name (e.g., 'vscode')"
                                },
                                "path": {
                                    "type": "string",
                                    "description": "File path within the repo (e.g., 'src/main.py' or 'package.json')"
                                },
                                "ref": {
                                    "type": "string",
                                    "description": "Branch name, tag, or commit SHA (e.g., 'main'). Default: 'main'"
                                },
                            },
                            "required": ["owner", "repo", "path", "ref"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["files"],
                "additionalProperties": False,
            },
        },
    }
]


def parse_github_pr_url(raw_url: str) -> dict:
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or parsed.netloc != "github.com":
        print(f"❌ Error: URL must start with https://github.com (got: {raw_url})")
        sys.exit(1)
    parts = parsed.path.strip("/").split("/")
    if len(parts) < 4 or parts[2] != "pull":
        print("❌ Error: URL does not look like a GitHub PR.")
        print("   Expected format: https://github.com/OWNER/REPO/pull/NUMBER")
        sys.exit(1)
    pr_number_str = parts[3]
    if not pr_number_str.isdigit():
        print(f"❌ Error: PR number must be an integer (got: '{pr_number_str}')")
        sys.exit(1)
    return {"owner": parts[0], "repo": parts[1], "number": int(pr_number_str)}


def fetch_patch(pr_url: str) -> tuple[str, bool]:
    patch_url = pr_url.rstrip("/") + ".patch"
    print(f"⬇️  Fetching patch: {patch_url}")
    response = requests.get(patch_url, headers={"User-Agent": "AIP444-Lab-05"})
    if not response.ok:
        print(f"❌ Error: Could not fetch patch (HTTP {response.status_code})")
        sys.exit(1)
    text = response.text
    truncated = False
    if len(text) > DIFF_MAX_CHARS:
        print(f"⚠️  Warning: Patch is {len(text):,} chars — truncating to {DIFF_MAX_CHARS:,}")
        text = text[:DIFF_MAX_CHARS]
        truncated = True
    print(f"✅ Patch fetched ({len(text):,} chars{'  [TRUNCATED]' if truncated else ''})")
    return text, truncated


def fetch_comments(owner: str, repo: str, issue_num: int) -> list[dict]:
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_num}/comments"
    print(f"⬇️  Fetching comments: {url}")
    headers = {
        "User-Agent": "AIP444-Lab-05",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    response = requests.get(url, headers=headers)
    if not response.ok:
        print(f"❌ Error: GitHub API returned HTTP {response.status_code}")
        if response.status_code == 403:
            print("   You may have hit the unauthenticated rate limit (60 req/hr). Wait and retry.")
        sys.exit(1)
    data = response.json()
    comments = [
        {"username": item["user"]["login"], "body": item["body"], "date": item["updated_at"]}
        for item in data
    ]
    print(f"✅ Fetched {len(comments)} comment(s)")
    return comments


def build_user_message(patch: str, truncated: bool, comments: list[dict], pr_url: str) -> str:
    if comments:
        comment_blocks = "\n".join(
            f'  <comment username="{c["username"]}" date="{c["date"]}">\n{c["body"]}\n  </comment>'
            for c in comments
        )
        thread_xml = f"<thread>\n{comment_blocks}\n</thread>"
    else:
        thread_xml = "<thread>\n  <!-- No comments on this PR -->\n</thread>"
    truncation_note = "\n...[Diff Truncated — patch exceeded 95,000 characters]..." if truncated else ""
    return f"""Please analyze the following GitHub Pull Request.

PR URL: {pr_url}

## CODE CHANGES (Patch)

```diff
{patch}{truncation_note}
```

## CONVERSATION THREAD

{thread_xml}
"""


def load_system_prompt() -> str:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    prompt_path = os.path.join(script_dir, "SYSTEM_PROMPT.md")
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        print(f"❌ Error: SYSTEM_PROMPT.md not found at {prompt_path}")
        sys.exit(1)


def call_openrouter_with_tools(system_prompt: str, user_message: str, model: str) -> str:
    """
    Calls OpenRouter with tool calling support.
    Loops until the LLM returns a text response (no more tool calls).
    """
    url = f"{OPENROUTER_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/AIP444-lab-05",
        "X-Title": "AIP444 Lab 05 - PR Advisor with Tools",
    }

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    max_iterations = 5
    iteration = 0

    while iteration < max_iterations:
        iteration += 1
        print(f"\n🔄 Iteration {iteration}: Calling LLM ({model})...")
        print("⏳ Waiting for response...\n")

        payload = {
            "model": model,
            "temperature": 0.3,
            "messages": messages,
            "tools": TOOLS,
            "tool_choice": "auto",
        }

        response = requests.post(url, headers=headers, json=payload, timeout=120)

        if not response.ok:
            raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")

        data = response.json()
        assistant_message = data["choices"][0]["message"]

        # Check if the LLM wants to call a tool
        if not assistant_message.get("tool_calls"):
            # No tool calls — final text response
            print("✅ LLM returned final response (no tool calls)")
            return assistant_message.get("content", "")

        # LLM wants to call tools
        tool_calls = assistant_message["tool_calls"]
        print(f"🔧 LLM requested {len(tool_calls)} tool call(s):")

        # Add assistant message with tool calls to history
        messages.append(assistant_message)

        # Execute each tool call
        for tool_call in tool_calls:
            fn_name = tool_call["function"]["name"]
            fn_args = json.loads(tool_call["function"]["arguments"])
            tool_call_id = tool_call["id"]

            print(f"   → {fn_name}({json.dumps(fn_args, indent=6)})")

            if fn_name == "read_github_files":
                result = read_github_files(fn_args["files"])
            else:
                result = f"❌ Unknown tool: {fn_name}"

            # Add tool result to messages
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": result,
            })

    return "⚠️ Max tool call iterations reached without a final response."


def analyze_pr(system_prompt: str, user_message: str) -> str:
    """Tries each model in order, returns first successful response."""
    for model in MODELS:
        print(f"\n🤖 Trying model: {model}")
        try:
            return call_openrouter_with_tools(system_prompt, user_message, model)
        except Exception as e:
            print(f"⚠️  {model} failed: {e}, trying next...")
            continue
    print("❌ All models failed")
    sys.exit(1)


def main():
    if len(sys.argv) != 2:
        print("Usage: python pr-advice.py <github-pr-url>")
        print("Example: python pr-advice.py https://github.com/microsoft/vscode/pull/289801")
        sys.exit(1)

    pr_url = sys.argv[1].strip()
    pr_info = parse_github_pr_url(pr_url)

    print(f"\n📌 PR Identified:")
    print(f"   Owner  : {pr_info['owner']}")
    print(f"   Repo   : {pr_info['repo']}")
    print(f"   PR #   : {pr_info['number']}")
    print()

    patch, truncated = fetch_patch(pr_url)
    comments = fetch_comments(pr_info["owner"], pr_info["repo"], pr_info["number"])

    system_prompt = load_system_prompt()
    user_message = build_user_message(patch, truncated, comments, pr_url)

    print(f"\n📝 Prompt stats:")
    print(f"   System prompt : {len(system_prompt):,} chars")
    print(f"   User message  : {len(user_message):,} chars")
    print()

    report = analyze_pr(system_prompt, user_message)

    print("\n" + "=" * 60)
    print(report)
    print("=" * 60)

    output_path = f"pr-report-{pr_info['owner']}-{pr_info['repo']}-{pr_info['number']}.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# PR Analysis Report\n\n")
        f.write(f"**PR URL:** {pr_url}\n\n")
        f.write(f"**Generated:** {run_date}\n\n")
        f.write("---\n\n")
        f.write(report)

    print(f"\n💾 Report saved to: {output_path}")


if __name__ == "__main__":
    main()
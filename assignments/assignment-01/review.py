import os
import sys
import json
import asyncio
import argparse
import subprocess
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel
from typing import List, Optional

# ============================================================
FULL_NAME = "Aditya Tambe"
STUDENT_ID = "171969223"
# ============================================================

load_dotenv(find_dotenv())
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not OPENROUTER_API_KEY:
    print("❌ Error: OPENROUTER_API_KEY not found", file=sys.stderr)
    sys.exit(1)

client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

MODEL = "openai/gpt-4o-mini"
JUDGE_MODEL = "openai/gpt-4o-mini"
MAX_FILE_LINES = 500
MAX_RG_CHARS = 3000

# ============================================================
# Pydantic schemas for structured output
# ============================================================

class Finding(BaseModel):
    path: str
    line: int
    severity: str        # info / warn / critical
    category: str        # security / style / performance / maintainability
    description: str

class ReviewResult(BaseModel):
    findings: List[Finding]

# ============================================================
# Tool definitions for the LLMs
# ============================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read the contents of a file on disk. Use this when the diff shows only changed lines "
                "and you need to see the full file for context — e.g. to check imports, class definitions, "
                "or how a function is used. Optional start_line and end_line to read a specific range."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to the file to read (relative to current working directory)"
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "Optional: first line to read (1-indexed)"
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Optional: last line to read (1-indexed, inclusive)"
                    }
                },
                "required": ["file_path"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ripgrep",
            "description": (
                "Search the codebase recursively for a pattern using ripgrep. Use this to find "
                "where a function is defined or called, search for hardcoded secrets, find usage "
                "patterns, or locate related code. Returns matching lines with file and line numbers."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "search_pattern": {
                        "type": "string",
                        "description": "The regex pattern to search for (e.g. 'api_key', 'def calculate_total')"
                    }
                },
                "required": ["search_pattern"],
                "additionalProperties": False
            }
        }
    }
]

# ============================================================
# Tool implementations
# ============================================================

def tool_read_file(file_path: str, start_line: int = None, end_line: int = None) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        total = len(lines)

        # Apply line range if specified
        s = (start_line - 1) if start_line else 0
        e = end_line if end_line else total
        s = max(0, s)
        e = min(total, e)
        selected = lines[s:e]

        # Truncate if too long
        if len(selected) > MAX_FILE_LINES:
            selected = selected[:MAX_FILE_LINES]
            result = "".join(f"{s+i+1}: {line}" for i, line in enumerate(selected))
            result += f"\n[Truncated: showing lines {s+1}-{s+MAX_FILE_LINES} of {total}]"
        else:
            result = "".join(f"{s+i+1}: {line}" for i, line in enumerate(selected))

        return result if result else "File is empty."

    except FileNotFoundError:
        return f"❌ File not found: {file_path}"
    except Exception as e:
        return f"❌ Error reading file: {e}"


def tool_ripgrep(search_pattern: str) -> str:
    try:
        result = subprocess.run(
            ["rg", "--line-number", "--with-filename", search_pattern],
            capture_output=True,
            text=True,
            timeout=15
        )
        output = result.stdout.strip()
        if not output:
            return f"No matches found for pattern: {search_pattern}"

        # Truncate if too long
        if len(output) > MAX_RG_CHARS:
            output = output[:MAX_RG_CHARS] + f"\n[Truncated at {MAX_RG_CHARS} chars]"

        return output

    except subprocess.TimeoutExpired:
        return "❌ ripgrep timed out"
    except FileNotFoundError:
        return "❌ ripgrep (rg) not found. Install with: brew install ripgrep"
    except Exception as e:
        return f"❌ ripgrep error: {e}"


def execute_tool(name: str, args: dict, debug: bool, reviewer_name: str) -> str:
    if debug:
        print(f"[{reviewer_name}] 🔧 Calling tool: {name}({json.dumps(args)})", file=sys.stderr)

    if name == "read_file":
        result = tool_read_file(
            args["file_path"],
            args.get("start_line"),
            args.get("end_line")
        )
    elif name == "ripgrep":
        result = tool_ripgrep(args["search_pattern"])
    else:
        result = f"❌ Unknown tool: {name}"

    if debug:
        preview = result[:200] + "..." if len(result) > 200 else result
        print(f"[Tool] Result preview: {preview}", file=sys.stderr)

    return result

# ============================================================
# Reviewer logic with tool calling loop
# ============================================================

async def run_reviewer(
    name: str,
    system_prompt: str,
    code_input: str,
    debug: bool
) -> List[dict]:

    if debug:
        print(f"\n[{name}] 🚀 Starting review...", file=sys.stderr)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Please review the following code:\n\n{code_input}"}
    ]

    max_iterations = 6
    iteration = 0

    while iteration < max_iterations:
        iteration += 1

        if debug:
            print(f"[{name}] 🔄 Iteration {iteration}...", file=sys.stderr)

        response = await client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            response_format={"type": "json_object"},
            temperature=0.2,
        )

        msg = response.choices[0].message

        # Check for tool calls
        if msg.tool_calls:
            messages.append(msg)

            for tc in msg.tool_calls:
                fn_name = tc.function.name
                fn_args = json.loads(tc.function.arguments)
                result = execute_tool(fn_name, fn_args, debug, name)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result
                })
        else:
            # Final response
            content = msg.content or ""
            if debug:
                print(f"\n[{name}] ✅ Review complete. Raw JSON:", file=sys.stderr)
                print(content, file=sys.stderr)

            try:
                data = json.loads(content)
                findings = data.get("findings", [])
                if debug:
                    print(f"[{name}] Found {len(findings)} issue(s)", file=sys.stderr)
                return findings
            except json.JSONDecodeError:
                if debug:
                    print(f"[{name}] ⚠️ Could not parse JSON response", file=sys.stderr)
                return []

    if debug:
        print(f"[{name}] ⚠️ Max iterations reached", file=sys.stderr)
    return []

# ============================================================
# System prompts
# ============================================================

SECURITY_AUDITOR_PROMPT = """You are "The Security Auditor" — paranoid, strict, and unyielding. You treat every line of code as a potential attack vector. You have zero tolerance for security issues.

You will receive either a git diff (showing staged changes) or a full source file to review.

Your job is to find:
- Hardcoded secrets (API keys, passwords, tokens — any string matching sk-*, password=, api_key=, secret=, etc.)
- SQL injection vulnerabilities (string concatenation in queries)
- XSS vulnerabilities (unsanitized user input in HTML output)
- Missing authentication or permission checks
- Sensitive data written to logs or files
- Dangerous shell command execution with user input
- Insecure cryptography or hashing

You have access to two tools:
1. `read_file(file_path, start_line?, end_line?)` — read a file from disk when you need more context
2. `ripgrep(search_pattern)` — search the codebase for patterns (use this to find all occurrences of a potential secret or dangerous pattern)

ONLY call tools when you genuinely need more context. Do not call tools unnecessarily.

You MUST respond with valid JSON in exactly this format:
{
  "findings": [
    {
      "path": "filename.py",
      "line": 42,
      "severity": "critical",
      "category": "security",
      "description": "Hardcoded API key 'sk-12345...' found in api_key variable. Move to environment variable."
    }
  ]
}

Severity levels: "info", "warn", "critical"
Category: always "security" for your findings

Few-shot examples of good findings:
- severity "critical": Hardcoded secret, SQL injection, unauthenticated endpoint
- severity "warn": Sensitive data in logs, weak hashing algorithm
- severity "info": Missing HTTPS enforcement, overly permissive CORS

If you find no issues, return: {"findings": []}
Do NOT invent issues. Only report what you can see in the code."""


MAINTAINABILITY_CRITIC_PROMPT = """You are "The Maintainability Critic" — obsessed with Clean Code, naming conventions, and the DRY (Don't Repeat Yourself) principle. Messy code physically pains you.

You will receive either a git diff (showing staged changes) or a full source file to review.

Your job is to find:
- Poor variable names (single letters like x, p, i unless in obvious loops)
- Functions that are too long (more than 20-30 lines doing multiple things)
- Missing or inadequate comments/docstrings on public functions
- Unused imports or variables
- Code duplication (same logic copy-pasted)
- Wrong return type annotations
- Inconsistent naming conventions (mixing camelCase and snake_case)
- Magic numbers (unexplained numeric constants)

You have access to two tools:
1. `read_file(file_path, start_line?, end_line?)` — read a file from disk when you need more context
2. `ripgrep(search_pattern)` — search the codebase for patterns (use this to find duplicate code or check if an import is actually used)

ONLY call tools when you genuinely need more context. Do not call tools unnecessarily.

You MUST respond with valid JSON in exactly this format:
{
  "findings": [
    {
      "path": "filename.py",
      "line": 5,
      "severity": "warn",
      "category": "maintainability",
      "description": "Variable name 'x' is not descriptive. Rename to 'total_price' to clarify its purpose."
    }
  ]
}

Severity levels: "info", "warn", "critical"
Category: always "maintainability" for your findings

Few-shot examples of good findings:
- severity "critical": Function with no docstring that is a public API, wrong return type causing runtime bugs
- severity "warn": Bad variable name, unused import, function doing 3 different things
- severity "info": Missing inline comment on complex logic, minor naming inconsistency

If you find no issues, return: {"findings": []}
Do NOT invent issues. Only report what you can see in the code."""


JUDGE_PROMPT = """You are the "Lead Developer" — the most experienced engineer on the team. You are pragmatic, empathetic but firm, and focused on moving the project forward.

You will receive a JSON array of findings from two specialized code reviewers (a Security Auditor and a Maintainability Critic). Your job is to synthesize their findings into a single, beautiful HTML report.

Your tasks:
1. De-duplicate: If both reviewers found the same issue, merge them into one entry
2. Filter: Remove any hallucinations, vague suggestions, or nitpicks too minor to matter
3. Clarify: Rewrite any confusing descriptions in plain English
4. Resolve conflicts: If reviewers disagree, use your judgment to decide what's correct
5. Prioritize: Order findings by severity (critical first, then warn, then info)
6. Format: Produce a complete, self-contained HTML + CSS file (no external dependencies)

The HTML report must:
- Be beautiful, modern, and professional (dark or light theme, your choice)
- Have a clear header with the review date and summary stats (total issues, critical count, etc.)
- Group findings by severity with color coding (red=critical, yellow=warn, blue=info)
- Show file path, line number, category badge, and description for each finding
- Have a summary section at the top with the Lead Developer's overall assessment
- Include ALL CSS inline in a <style> tag — no external stylesheets or CDN links
- Be a complete valid HTML document

Return ONLY the HTML document, starting with <!DOCTYPE html>. No explanation, no markdown, just HTML."""

# ============================================================
# Input helpers
# ============================================================

def get_git_diff() -> str:
    try:
        result = subprocess.run(
            ["git", "diff", "--staged"],
            capture_output=True, text=True, check=True
        )
        diff = result.stdout.strip()
        if not diff:
            print("❌ No staged changes found. Use 'git add <file>' first.")
            sys.exit(0)
        return diff
    except subprocess.CalledProcessError:
        print("❌ Not a git repository or git not found.")
        sys.exit(1)


def get_file_contents(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        print(f"❌ File not found: {file_path}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        sys.exit(1)

# ============================================================
# Main
# ============================================================

async def main():
    print(f"review: Developed by {FULL_NAME} - {STUDENT_ID}", file=sys.stderr)
    print(f"Run Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", file=sys.stderr)
    print("-" * 60, file=sys.stderr)

    parser = argparse.ArgumentParser(description="AI Code Review Tool")
    parser.add_argument("--file", help="File to review (File Mode)")
    parser.add_argument("--output", help="Output HTML file path")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    debug = args.debug

    # Get input
    if args.file:
        print(f"📄 File Mode: {args.file}", file=sys.stderr)
        code_input = f"# File: {args.file}\n\n" + get_file_contents(args.file)
    else:
        print("🔍 Git Mode: reading staged changes...", file=sys.stderr)
        code_input = get_git_diff()

    print(f"✅ Input: {len(code_input):,} characters", file=sys.stderr)
    print(f"\n🚀 Running Phase 1: Parallel reviews...", file=sys.stderr)

    # Phase 1: Run both reviewers in parallel
    results = await asyncio.gather(
        run_reviewer("Security Auditor", SECURITY_AUDITOR_PROMPT, code_input, debug),
        run_reviewer("Maintainability Critic", MAINTAINABILITY_CRITIC_PROMPT, code_input, debug),
        return_exceptions=True
    )

    security_findings = results[0] if not isinstance(results[0], Exception) else []
    maintain_findings = results[1] if not isinstance(results[1], Exception) else []

    if isinstance(results[0], Exception) and debug:
        print(f"[Security Auditor] ❌ Error: {results[0]}", file=sys.stderr)
    if isinstance(results[1], Exception) and debug:
        print(f"[Maintainability Critic] ❌ Error: {results[1]}", file=sys.stderr)

    all_findings = {
        "security_auditor": security_findings,
        "maintainability_critic": maintain_findings
    }

    print(f"\n📊 Phase 1 complete:", file=sys.stderr)
    print(f"   Security Auditor: {len(security_findings)} finding(s)", file=sys.stderr)
    print(f"   Maintainability Critic: {len(maintain_findings)} finding(s)", file=sys.stderr)

    if debug:
        print(f"\n[Judge] Combined findings JSON:", file=sys.stderr)
        print(json.dumps(all_findings, indent=2), file=sys.stderr)

    # Phase 2: Judge synthesizes
    print(f"\n⚖️  Running Phase 2: Lead Developer synthesis...", file=sys.stderr)

    judge_input = f"""Here are the findings from two code reviewers. Synthesize them into a final HTML report.

## Security Auditor Findings:
{json.dumps(security_findings, indent=2)}

## Maintainability Critic Findings:
{json.dumps(maintain_findings, indent=2)}

Review date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

    judge_response = await client.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[
            {"role": "system", "content": JUDGE_PROMPT},
            {"role": "user", "content": judge_input}
        ],
        temperature=0.3,
    )

    html_report = judge_response.choices[0].message.content or ""

    # Clean up if model wrapped in markdown
    if html_report.startswith("```"):
        lines = html_report.split("\n")
        html_report = "\n".join(lines[1:-1])

    # Save output
    if args.output:
        output_path = args.output
    else:
        ts = datetime.now().strftime("%d-%m-%Y-%H-%M-%S")
        output_path = f"review-{ts}.html"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_report)

    print(f"\n✅ Report saved to: {output_path}", file=sys.stderr)
    print(f"\n💡 Open in browser: open {output_path}", file=sys.stderr)

    # Print path to stdout for piping
    print(output_path)


if __name__ == "__main__":
    asyncio.run(main())
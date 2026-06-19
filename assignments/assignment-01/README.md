# Assignment 1 — AI Code Review CLI (`review`)

A Python CLI tool that runs two parallel AI "reviewer" agents (Security Auditor +
Maintainability Critic) over a git diff or a single file, then has a third
"Lead Developer" agent synthesize their findings into a single, polished HTML
report.

## Architecture

```
                 ┌─────────────────────┐
 Input ─────────▶│  Git diff or file    │
 (--file / git)  └─────────┬────────────┘
                            │ same input, two system prompts
              ┌─────────────┴─────────────┐
              ▼                            ▼
   ┌─────────────────────┐      ┌─────────────────────────┐
   │  Security Auditor    │      │ Maintainability Critic   │
   │  (low temp, JSON)     │      │ (low-med temp, JSON)     │
   │  tools: read_file,    │      │ tools: read_file,        │
   │         ripgrep       │      │        ripgrep           │
   └──────────┬────────────┘      └────────────┬─────────────┘
              │  asyncio.gather (parallel)       │
              └───────────────┬──────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │   Lead Developer     │
                    │   (the "Judge")       │
                    │   no tools, dedupes,  │
                    │   filters, writes     │
                    │   final HTML report   │
                    └──────────┬────────────┘
                               ▼
                  review-DD-MM-YYYY-HH-MM-SS.html
```

Phase 1 runs both reviewers concurrently with `asyncio.gather`, each with its
own system prompt and the same two function-calling tools (`read_file`,
`ripgrep`). Each reviewer is told to return JSON only (`response_format:
json_object`) following a strict `{"findings": [...]}` schema. Phase 2 takes
both JSON arrays, hands them to a third model with no tools, and asks it to
de-duplicate, filter, resolve conflicts, and render a self-contained HTML+CSS
report.

## Setup

1. Install Python 3.10+ and [ripgrep](https://github.com/BurntSushi/ripgrep)
   (`rg` must be on your `PATH` — e.g. `brew install ripgrep`,
   `sudo apt install ripgrep`, or `choco install ripgrep`).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your own OpenRouter API key:
   ```bash
   cp .env.example .env
   # then edit .env and paste your key
   ```
   **Never commit your `.env` file.** It is already excluded via `.gitignore`.

## Usage

**File Mode** — review a specific file on disk:
```bash
python review.py --file bad-code.py
python review.py --debug --file bad-code.py
```

**Git Mode** — review currently staged changes (default, no flags needed):
```bash
git add README.md
python review.py
```

**Flags:**
| Flag | Description |
|---|---|
| `--file <path>` | Run in File Mode against a specific file instead of `git diff --staged` |
| `--debug` | Print detailed execution logs (reviewer start/finish, tool calls, tool outputs, raw JSON) to `stderr` |
| `--output <path>` | Custom path for the HTML report (default: `review-DD-MM-YYYY-HH-MM-SS.html`) |

If there is nothing to review (no staged changes, or the file can't be read),
the tool exits with a clear error message instead of calling the LLM.

## Reviewer Assistants Implemented

I implemented **2 of the 5** reviewer personas, as required:

1. **The Security Auditor** — paranoid, zero-tolerance persona; scans for
   hardcoded secrets, SQL injection, XSS, missing auth checks, and sensitive
   data leaking into logs. Low temperature (0.2) for consistent, precise
   findings, since false positives/negatives matter most here.
2. **The Maintainability Critic** — Clean Code purist; flags bad variable
   names, oversized functions, unused imports, duplicated logic, and
   inconsistent naming. Same low temperature, since this still needs grounded,
   reproducible judgments rather than creative flourishes.

Both reviewers share the same two tools (`read_file`, `ripgrep`) but have
distinct system prompts that scope what they look for, explicitly tell them
the only tools available, and give few-shot examples of "good" findings at
each severity level so the model calibrates severity consistently.

## Tools

- **`read_file(file_path, start_line?, end_line?)`** — implemented with only
  the Python standard library (`open()`). Returns line-numbered output,
  optionally sliced to a range, and truncates any file longer than
  `MAX_FILE_LINES` (500) lines to avoid blowing up the context window on
  things like `package-lock.json`.
- **`ripgrep(search_pattern)`** — shells out to the `rg` binary via
  `subprocess.run`, capturing `stdout` and truncating results past
  `MAX_RG_CHARS` (3000) characters. Returns a clear error string if `rg` is
  not installed or the search times out, rather than crashing.

## Golden Dataset

`bad-code.py` is a deliberately broken Python file used to validate the
tool end-to-end. It contains:
- A hardcoded API key and password (`security`)
- A SQL injection vulnerability via string concatenation (`security`)
- Single-letter variable names `x` / `p` (`maintainability`)
- Unused imports (`sys`, `os`) (`maintainability`)
- A wrong return type annotation (`int` declared, `float` returned)
- An O(n²) nested loop
- Sensitive data written to a plaintext log file

Run the golden dataset check with:
```bash
python review.py --debug --file bad-code.py
```
This should show, on `stderr`: both reviewers starting, their tool calls
(e.g. `[Security Auditor] 🔧 Calling tool: ripgrep(...)`), the raw JSON each
reviewer returns, and finally the saved HTML report path on `stdout`.

## Reflection

**What instructions did you give your reviewer assistants to ensure they
didn't hallucinate and produce useful responses?**
Each system prompt explicitly lists only the categories of issue that
reviewer is responsible for, states the exact tool names available and when
to call them ("ONLY call tools when you genuinely need more context"),
provides a few-shot list of example findings at each severity level so the
model has a calibration anchor, and ends with an explicit
"Do NOT invent issues. Only report what you can see in the code." plus an
explicit "if you find no issues, return `{"findings": []}`" instruction so an
empty result is treated as valid rather than the model fabricating something
to fill the response.

**What issues did you have with the tools and how the assistants used them?**
_(Fill in based on your own testing — e.g. did a model call `ripgrep` with an
overly broad pattern and get truncated results? Did `read_file` get called on
huge files like `package-lock.json` before the truncation limit was added?
Did a model ever hallucinate a tool name not in the schema?)_

**Explain your technical process for creating the structured output responses
from the review assistants.**
Each reviewer is called with `response_format={"type": "json_object"}` and a
system prompt that spells out the exact JSON shape expected
(`{"findings": [{"path", "line", "severity", "category", "description"}]}`).
After the tool-calling loop finishes (the model stops requesting tools), the
final message content is parsed with `json.loads`; if parsing fails the
reviewer simply returns an empty findings list rather than crashing the whole
run, so one bad reviewer can't take down the synthesis phase.

**Which models did you try and why? Which model did you end up using? How
much does it cost to do a review, on average?**
_(Fill in with your actual experiments — current code uses
`openai/gpt-4o-mini` for both reviewers and the judge via OpenRouter. Note
what else you tried, e.g. free models, and why you settled on this one —
cost per 1K tokens, latency, JSON-mode reliability, etc. Check your
OpenRouter dashboard for actual per-run cost.)_

**Which AI tools did you use to help you write the code? What did you do
with them? How helpful were they?**
_(Fill in honestly — which assistant you used, what you asked it for
specifically, and what you had to fix or rewrite yourself.)_<!-- dogfood test -->

import os
import sys
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
import subprocess
from openai import OpenAI


FULL_NAME = "Aditya Tambe"
STUDENT_ID = "171969223"


run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


print(f"git-cm: Developed by {FULL_NAME} - {STUDENT_ID}")
print(f"Run Date: {run_date}")
print("--------------------------------------------------------------")

# Load .env from repo root
load_dotenv(find_dotenv())

# API Key Validation
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not OPENROUTER_API_KEY:
    print("❌ Error: OPENROUTER_API_KEY not found")
    sys.exit(1)

print("✅ API Key loaded successfully")


def get_staged_diff():
    try:
        result = subprocess.run(
            ["git", "diff", "--staged"],
            capture_output=True,
            text=True,
            check=True
        )
        diff = result.stdout.strip()
        if not diff:
            print("❌ No staged changes found.")
            sys.exit(1)
        print(f"✅ Diff found: {len(diff)} characters")
        return diff
    except subprocess.CalledProcessError:
        print("❌ Not a git repo.")
        sys.exit(1)


# Detect --creative flag
is_creative = "--creative" in sys.argv

def generate_commit_message(diff):
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
    )

    # Set temperature and system prompt based on mode
    if is_creative:
        temperature = 1.5
        system_prompt = (
            "Arr, ye be a scallywag LLM aboard the SS GitCommit! "
            "Ye must write commit messages in 17th Century Pirate slang using Gitmoji. "
            "Start with a relevant emoji, then write the message like a pirate would. "
            "For example: '🏴‍☠️ Arrr! We've plundered a new login feature from Davy Jones locker!' "
            "Keep it short, fun, and Pirate-themed. No Markdown, no explanation, just the commit message."
        )
    else:
        temperature = 0.1
        system_prompt = (
            "You are an LLM running in a CLI tool that writes semantic commit messages. "
            "You will be given a git diff. Output ONLY the commit message using the "
            "Conventional Commits format (e.g., 'feat: add logging'). "
            "Plain text only — no Markdown, no explanation, no quotes."
        )

    models = [
        "google/gemma-4-31b-it:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "mistralai/mistral-7b-instruct:free",
        "qwen/qwen3-8b:free",
        "deepseek/deepseek-v4-flash:free",
        "openai/gpt-oss-20b:free",
        "meta-llama/llama-3.2-3b-instruct:free",
        "nousresearch/hermes-3-llama-3.1-405b:free",
    ]

    for model in models:
        try:
            print(f"  Trying model: {model}")
            response = client.chat.completions.create(
                model=model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": diff}
                ]
            )
            return response.choices[0].message.content.strip()

        except Exception as e:
            print(f"  ⚠️ Model {model} failed: retrying next...")
            continue

    print("❌ All models failed. Try again in a moment.")
    sys.exit(1)

# Run
diff = get_staged_diff()

if is_creative:
    print("\n🎨 Creative mode enabled — pirate mode activated! 🏴‍☠️")
else:
    print("\n🤖 Generating commit message...")

commit_message = generate_commit_message(diff)
print(f"\n✅ Suggested commit message:\n\n  {commit_message}\n")# git-cm: AI-powered commit message generator

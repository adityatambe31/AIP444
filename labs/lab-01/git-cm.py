import os
import sys
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
import subprocess

# Student Information
FULL_NAME = "Aditya Tambe"
STUDENT_ID = "171969223"

# Current date and time
run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# Identity Header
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

# Call the function
diff = get_staged_diff()
import os
import sys
from datetime import datetime
from dotenv import load_dotenv, find_dotenv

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
    print("Error: OPENROUTER_API_KEY not found")
    sys.exit(1)

print("API Key loaded successfully")
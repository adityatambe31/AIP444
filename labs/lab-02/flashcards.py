import os
import sys
import re
import argparse
from datetime import datetime
from dotenv import load_dotenv, find_dotenv
from openai import OpenAI

# ============================================================
FULL_NAME = "Aditya Tambe"
STUDENT_ID = "171969223"
# ============================================================

run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

print(f"flashcards: Developed by {FULL_NAME} - {STUDENT_ID}")
print(f"Run Date: {run_date}")
print("--------------------------------------------------------------")

# --- API Key ---
load_dotenv(find_dotenv())

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_API_KEY:
    print("❌ Error: OPENROUTER_API_KEY not found")
    sys.exit(1)

print("✅ API Key loaded successfully")

# --- Argument Parsing ---
def parse_arguments():
    parser = argparse.ArgumentParser(
        description='Generate ACE flashcards from course notes'
    )
    parser.add_argument(
        'notes_path',
        help='Path to the notes file (Markdown, HTML, or text)'
    )
    parser.add_argument(
        '--cards',
        type=int,
        default=3,
        help='Number of flashcards to generate (1-5, default: 3)'
    )

    args = parser.parse_args()

    if args.cards < 1 or args.cards > 5:
        parser.error('--cards must be between 1 and 5')

    return args

# --- File Reader ---
def get_file_contents(path, description):
    for encoding in ['utf-8', 'utf-16', 'latin-1']:
        try:
            with open(path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except FileNotFoundError:
            print(f"❌ Error: {description} not found: {path}")
            sys.exit(1)
        except Exception as err:
            print(f"❌ Error reading {description}: {path}")
            print(f"   {err}")
            sys.exit(1)
    print(f"❌ Error: Could not decode {description}: {path}")
    sys.exit(1)

# --- Parse Args ---
args = parse_arguments()
notes_path = args.notes_path
num_cards = args.cards

# --- Load Files ---
system_prompt = get_file_contents('SYSTEM_PROMPT.md', 'System prompt file')
notes_content = get_file_contents(notes_path, 'Notes file')

print(f"✅ Notes loaded: {notes_path} ({len(notes_content)} characters)")

# --- Content Length Check (edge case guard) ---
stripped = notes_content.strip()
sentences = [s.strip() for s in re.split(r'[.!?]', stripped) if len(s.strip()) > 10]
if len(sentences) < num_cards:
    print(f"\n⚠️  INSUFFICIENT CONTENT")
    print(f"The notes do not contain enough information to generate {num_cards} flashcard(s) without hallucinating.")
    print(f"Reason: Found approximately {len(sentences)} usable sentence(s), but {num_cards} card(s) require at least {num_cards} distinct concepts.")
    print(f"Suggestion: Please provide more detailed course notes with at least one paragraph per flashcard requested.")
    sys.exit(0)

print(f"🃏 Generating {num_cards} flashcard(s)...\n")

# --- Generate Cards One at a Time ---
def generate_single_card(client, system_prompt, notes_content, card_number, total_cards, models):
    user_prompt = f"""Generate exactly 1 ACE flashcard from the course notes below.
This is card {card_number} of {total_cards} total cards needed.

Pick a concept from the notes that has NOT already been covered. Focus on a distinct topic.

RULES:
- EVIDENCE must be a verbatim quote copied word-for-word from the notes
- MISCONCEPTION must be first-person student voice: "I think..." or "I thought..."
- CHALLENGE must expand all acronyms e.g. Large Language Model (LLM)
- CORRECTION must use your own words, do NOT repeat the EVIDENCE quote
- If the notes are too short (fewer than 3 sentences or only 1 concept), output the INSUFFICIENT CONTENT message instead of a card
- Output ONLY the card in === CARD {card_number} === format, nothing else

<notes>
{notes_content}
</notes>

Output only the single card now. Start with === CARD {card_number} ===
"""

    for model in models:
        try:
            response = client.chat.completions.create(
                model=model,
                temperature=0.3,
                max_tokens=800,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
            )
            return response.choices[0].message.content.strip(), model
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "rate" in err_str.lower():
                continue
            continue
    return None, None


client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

models = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "meta-llama/llama-3.3-70b-instruct",
    "mistralai/mistral-7b-instruct:free",
    "qwen/qwen3-8b:free",
]

all_cards = []

for i in range(1, num_cards + 1):
    print(f"  🤖 Generating card {i} of {num_cards}...")
    card_text, used_model = generate_single_card(client, system_prompt, notes_content, i, num_cards, models)

    if not card_text:
        print(f"  ❌ Failed to generate card {i}")
        continue

    matches = re.findall(r'(=== CARD \d+ ===.*?===)', card_text, re.DOTALL)
    if not matches:
        if '=== CARD' in card_text:
            matches = [card_text[card_text.index('=== CARD'):]]

    if matches:
        all_cards.append(matches[0])
        print(f"  ✅ Card {i} done")
    else:
        print(f"  ⚠️  Card {i} had wrong format, skipping")

if not all_cards:
    print("❌ No cards generated.")
    sys.exit(1)

print(f"\n✅ Generated {len(all_cards)} flashcard(s):\n")
print("=" * 60)
for card in all_cards:
    print(card.strip())
    print()
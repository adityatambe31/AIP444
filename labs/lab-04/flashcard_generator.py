import os
from openai import OpenAI
from dotenv import load_dotenv, find_dotenv
from schemas import FlashcardResponse

load_dotenv(find_dotenv())

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

def get_system_prompt():
    with open("SYSTEM_PROMPT.md", "r", encoding="utf-8") as f:
        return f.read()

async def generate_flashcards(notes: str, cards: int) -> FlashcardResponse:
    system_prompt = get_system_prompt()

    user_prompt = f"""Generate exactly {cards} ACE flashcard(s) from the course notes below.

<notes>
{notes}
</notes>

Return exactly {cards} flashcards as JSON matching the schema. Each card must have:
application, challenge, answer, evidence, misconception, correction.
EVIDENCE must be a verbatim quote from the notes above.
MISCONCEPTION must use first-person student voice: "I think..." or "I thought..."
CHALLENGE must expand all acronyms.
"""

    completion = client.beta.chat.completions.parse(
        model="openai/gpt-4.1-nano",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format=FlashcardResponse,
    )

    return completion.choices[0].message.parsed
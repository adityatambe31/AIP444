from pydantic import BaseModel, Field
from typing import List

class Flashcard(BaseModel):
    application: str = Field(description="1-2 sentence real-world workplace task where this concept is needed")
    challenge: str = Field(description="A specific problem to solve in the scenario. Expand all acronyms")
    answer: str = Field(description="Correct solution with brief explanation")
    evidence: str = Field(description="Direct quote from source notes supporting this card")
    misconception: str = Field(description="Quote of what a junior developer/student might incorrectly believe")
    correction: str = Field(description="Why the misconception is wrong, citing the notes")

class FlashcardResponse(BaseModel):
    flashcards: List[Flashcard]
# ============================================================
# server.py — ACE Flashcard Generator API Server
# This is a FastAPI HTTP server that exposes a single POST endpoint
# at /api/generate. It accepts course notes and a card count,
# passes them to the AI flashcard generator, and returns structured
# JSON flashcards. It includes CORS support for cross-origin requests
# and process-time tracking for performance monitoring.
# ============================================================

import uvicorn
import time
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from flashcard_generator import generate_flashcards

# Create the FastAPI app instance
app = FastAPI()

# CORS middleware — allows any frontend or client to call this API
# allow_origins=["*"] means requests from any domain are accepted
# In production this should be restricted to specific trusted domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Process time middleware — wraps every request to measure how long it takes
# Adds X-Process-Time header to the response so we can monitor performance
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)  # run the actual route handler
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

# Pydantic model for input validation — FastAPI automatically parses
# the incoming JSON body and validates it against this schema.
# If notes is missing or cards is not an integer, FastAPI rejects
# the request with a 422 error before our code runs.
class GenerateRequest(BaseModel):
    notes: str        # required — the course notes text
    cards: int = 3    # optional — number of cards, defaults to 3

# POST /api/generate — main endpoint
# Receives validated input, calls the AI generator, returns JSON flashcards
@app.post("/api/generate")
async def generate_cards(request: GenerateRequest):
    try:
        result = await generate_flashcards(request.notes, request.cards)
        return result
    except Exception as e:
        print(f"Server Error: {e}")
        # Return 500 with error details if something goes wrong
        raise HTTPException(status_code=500, detail=str(e))

# Entry point — start the uvicorn server on port 3000
if __name__ == "__main__":
    print("🚀 Server running on http://localhost:3000")
    uvicorn.run(app, host="0.0.0.0", port=3000)
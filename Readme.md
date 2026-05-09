# AIP444 - AI Programming

**Student:** Aditya Tambe  
**Student ID:** 171969223  
**Course:** AIP444  

---

## About This Repo

This is my private monorepo for all labs and assignments in AIP444. It contains my work throughout the term using LLMs and AI APIs.

## Repo Structure

```text
assignments/
  assignment-01/
  assignment-02/
labs/
  lab-01/
  lab-02/
  ...
.env              # NOT committed to git (see .gitignore)
.gitignore
README.md
```

## Tech Stack

- **Languages:** Python / Node.js
- **AI Provider:** OpenRouter.ai
- **Libraries:** `openai` SDK, `python-dotenv` (Python) / `dotenv` (Node.js)

## Setup

1. Clone the repo
2. Copy `.env.example` to `.env` and add your OpenRouter API key:
   ```
   OPENROUTER_API_KEY=sk-...
   ```
3. Navigate to a specific lab folder and install dependencies:

   **Python:**
   ```sh
   pip install openai python-dotenv
   ```

   **Node.js:**
   ```sh
   npm install
   ```

## Important

Never commit `.env` or any secrets to this repo.
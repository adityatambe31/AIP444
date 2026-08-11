# AI Job Search Assistant — Assignment 2

An end-to-end system that analyzes the job market, evaluates a resume against
real postings, and prepares targeted job applications, using OpenRouter for
all LLM calls and Tavily for web research.

## Setup

1. Python 3.11+ recommended.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in:
   - `OPENROUTER_API_KEY` — from https://openrouter.ai/keys
   - `TAVILY_API_KEY` — from https://tavily.com
4. Create a `postings/` directory in the project root and drop in **8+ job
   posting PDFs** (use "Print to PDF" from Indeed/LinkedIn/Workopolis/etc.).
   This directory is gitignored — it's personal input data, not code.

## Phase 1: Job Market Analysis

Processes all PDFs in `postings/`, extracts structured data per posting,
researches each company via web search, and produces an aggregated market
analysis.

```bash
python -m src.phase1_market --postings-dir postings/
```

Flags:
- `--verbose` / `--debug` — verbose diagnostic logging to stderr (extraction
  decisions, tool calls, LLM calls, validation results)
- `--force` — re-process every posting even if already extracted

**Re-runnable:** postings that haven't changed since the last run (tracked
by content hash in `data/jobs/_manifest.json`) are skipped automatically, so
adding new postings later and re-running only processes what's new.

Outputs:
- `data/jobs/<slug>.json` — one structured extraction per posting
- `data/analysis/market-analysis.json` — aggregated structured analysis
- `reports/market-analysis.md` — human-readable report

## Phase 2: Resume Gap Analysis

Extracts a structured profile from your resume, then diffs it against Phase 1's
market analysis to produce a triaged gap report.

```bash
python -m src.phase2_gap_analysis --resume path/to/resume.pdf
```

Accepts `.pdf` or `.docx` resumes. Requires Phase 1 to have already run (reads
`data/analysis/market-analysis.json`).

Flags:
- `--market-analysis PATH` — use a different market analysis file (default:
  `data/analysis/market-analysis.json`)
- `--verbose` / `--debug`
- `--force` — re-extract the resume even if unchanged since last run

**Design:** skill matching (resume vs. market) is computed deterministically in
code — set membership plus a small alias table (e.g. "JS" ↔ "JavaScript", "AWS"
↔ "Amazon Web Services) — the same "compute in code, narrate with the LLM" split
used in Phase 1's market report. The LLM only writes the parts that need
judgment: an honest fit summary, ranked recommendations, and "presentation
notes" — skills the resume's experience bullets imply you've actually used but
didn't list explicitly (a wording fix, not a real gap).

Outputs:
- `data/resume/<slug>.json` — structured resume extraction
- `data/analysis/gap-analysis.json` — structured gap analysis
- `reports/gap-analysis.md` — human-readable report: critical gaps (required
  skills missing, ranked by market %), nice-to-have gaps (preferred skills
  missing), matched skills, priority recommendations, and presentation notes

## Phase 3: Application Advisor

Takes **one new job posting PDF** (not one of the original 8+ used in Phase 1)
and produces a single-page HTML **application report** covering all five
required sections, using everything built up in Phases 1 and 2.

```bash
python -m src.phase3_advisor path/to/new-posting.pdf
```

Optional flags:
- `--resume PATH` — a Phase 2 resume JSON (default: most recently modified
  file in `data/resume/`)
- `--market-analysis PATH` — Phase 1's aggregated analysis (default:
  `data/analysis/market-analysis.json`)
- `--verbose` / `--debug`

**Pipeline** (composes existing Phase 1/2 pieces rather than rewriting them):
1. Extract the new posting -> `JobPosting` — reuses `src/extract_job.py`
2. Load the resume (Phase 2) and market analysis (Phase 1)
3. Research the company via web search — reuses `src/company_research.py`
4. Assess legitimacy — `src/legitimacy_agent.py`, a bounded tool-calling loop
   giving the LLM a `web_search` tool and a `domain_lookup` (WHOIS/RDAP) tool
   (`src/tools/domain_lookup.py`). RDAP is WHOIS's IETF-standardized
   HTTPS/JSON successor — same registrant org / country / registrar /
   registration date data, no extra binary dependency, no port-43 firewall
   issues. Registrant org/country are commonly privacy-redacted (expected,
   not itself a red flag); registration age is the most reliable signal.
5. Score fit — `src/fit_scoring.py`, a deterministic weighted skill-overlap
   score (required skills weighted 70%, preferred 30%) using the same
   `normalize_skill`/`skill_overlap` helpers Phase 2 uses, **mapped to a band
   + recommendation that actively encourages applying** per the assignment's
   scoring guidance (postings describe an ideal candidate, not a minimum
   bar): 80+ Strong fit / 50-79 Good fit / 30-49 Stretch / <30 Growth target.
   The system never tells a reasonable match "don't apply."
6. Generate resume adaptation, cover letter guidance, and interview prep —
   `src/advisor_content.py`, three narrow structured LLM calls grounded in
   the actual resume/posting/fit-diff content, each degrading independently
   if one call fails.
7. Render the report — `src/report_html.py` `render_application_report_html()`.

All LLM-facing schemas are deliberately narrow (`FitScoreNarrative`,
`LegitimacyNarrative`, `ResumeAdaptationNarrative`, etc.) rather than asking
the model to re-emit data already computed in code — deterministic fields
(scores, skill diffs, domain data) are merged in afterward. This is the same
lesson from Phase 2, where a combined schema triggered OpenRouter's
strict-mode "schema too complex" rejection on `anthropic/claude-sonnet-4.6`.

**Report sections** (`reports/application-report.html`), in required order:
1. **Legitimacy Assessment** — leads with a clear warning banner if the
   verdict isn't `likely_legitimate`; domain/WHOIS data, red flags, green
   flags, sources.
2. **Fit Assessment** — score, band, encouraging recommendation, matched/
   missing required and preferred skills, experience-fit note.
3. **Resume Adaptation** — concrete, posting-specific suggestions (not
   generic advice).
4. **Cover Letter Guidance** — points to emphasize, how to address gaps,
   company-specific angles (only when actually supported by research).
5. **Interview Prep** — likely questions tied to specific requirements,
   skills to brush up, company research topics, talking points.

Outputs:
- `reports/application-report.html` — the required single-page report
- `data/analysis/application-report.json` — structured dump of the same
  report (not a mandatory path, kept for eval spot-checks / debugging)

A sample report generated from mocked (non-API) data is included at
`reports/application-report.SAMPLE.html` so you can preview the layout
before spending API credits — **run the real command above before
submitting**, this sample is not a real evaluation.

## Evaluation

Run the commands above (Phase 1 → Phase 2 → Phase 3 on a couple of postings
representing different fit levels) and hand-compare the outputs against the
tables in `eval/extraction-spot-check.md`, `eval/scoring-check.md`,
`eval/legitimacy-check.md`, and `eval/failure-analysis.md`.

## Extras

- **`src/bonus_batch_advisor.py`** — not part of the required Phase 3 flow,
  but reuses the same `fit_scoring.py`/`legitimacy_agent.py` building blocks
  to rank *every* posting already in `data/jobs/` (from Phase 1) against your
  resume in one batch, instead of one new posting at a time:
  ```bash
  python -m src.bonus_batch_advisor --resume data/resume/aditya-resume.json
  ```
  Writes `data/analysis/application-advisory.json` and
  `reports/application-advisory.html` (one card per posting, sorted by fit).

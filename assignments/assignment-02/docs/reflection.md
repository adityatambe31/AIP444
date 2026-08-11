# Reflection

> Sections below are drafted from what the codebase itself shows (architecture,
> prompts, model config, actual bugs found during eval). Paragraphs marked
> **TODO** need your own first-hand answer — I can't infer your actual
> iteration count, spend, or which non-coding AI tools you used from the code
> alone. Fill those in, then delete this note.

## 1. Workflows vs. agents — and why

The system is a **hybrid**, and deliberately not a single design choice
applied everywhere:

- **Deterministic pipeline** for anything with a knowable, fixed sequence of
  steps: Phase 1 extraction (PDF → text → one structured-output LLM call →
  validate → save), Phase 2's resume parse, and the skill-matching/fit-scoring
  math in `fit_scoring.py`. These are computed in code, not asked of the LLM,
  specifically so the numbers are reproducible and auditable — the LLM is only
  asked to narrate a result that's already been computed (`fit_scoring.py`,
  `gap_analysis.py`), not to re-derive it. This "compute in code, narrate with
  the LLM" split is used consistently across Phase 2 and Phase 3.
- **Bounded agentic loop** for anything that requires open-ended
  investigation: company research (`company_research.py`) and the legitimacy
  check (`legitimacy_agent.py`) both let the model decide what to search for
  and when it has enough information, rather than hard-coding a fixed search
  sequence — a scam posting and a legitimate one don't need the same
  investigation steps. Both loops are capped at `MAX_TOOL_STEPS = 4` as a hard
  guardrail against runaway cost/latency, and both end with one final
  *structured* synthesis call — deliberately split from the tool-calling turns
  because, per the code comments, not every OpenRouter-routed provider
  supports `tool_choice` + strict `json_schema` mode reliably in the same
  call.

The deciding factor throughout: use an agent only where the task genuinely
requires judgment about *what to look up next* (research, legitimacy
investigation); use a deterministic pipeline everywhere the steps and
computation are fixed and should be consistent across runs (extraction
shape, skill-overlap scoring).

## 2. Prompt engineering for extraction consistency

Two choices mattered most, both visible directly in `extract_job.py`:

1. **Explicit negative examples in the system prompt**, not just a schema
   description. The initial extractions pulled things like "eligible to work
   in Canada" and degree requirements into `required_skills`, so the prompt
   now explicitly lists what does *not* belong in that field (education,
   work-authorization language, years-of-experience statements, generic
   unnamed soft-skill boilerplate) and tells the model where each of those
   actually belongs instead.
2. **Explicit date grounding for `posting_age_days`.** The prompt passes both
   today's date and the PDF's estimated capture date, and gives the model an
   explicit rule for relative dates ("posted 3 days ago" → relative to capture
   date, not extraction date) vs. absolute dates vs. no date present at all
   (`null`). Without this, posting age becomes ambiguous the moment the
   extractor runs on a different day than the posting was captured.

The extraction spot-check (`eval/extraction-spot-check.md`) also surfaced a
remaining gap worth naming here: postings that phrase a requirement as
"familiarity with at least one of X/Y/Z" or "e.g., tool A or similar" still
get flattened into individually-required hard skills rather than an
either/or set. The negative-example instructions fixed the education/
work-authorization leakage but don't yet handle this "illustrative list vs.
hard requirement" distinction — a good next prompt-engineering iteration.

## 3. Legitimacy agent design

**Signals prioritized** (from `legitimacy_agent.py`'s system prompt):
domain registration age via WHOIS/RDAP is treated as the anchor signal, since
it's the one most scam operations can't fake cheaply, alongside whether the
role appears on the company's *own* careers page (not just a third-party job
board) and whether contact-email domain matches the claimed company. PII/
payment requests are treated as the most severe single red flag — the system
prompt requires the recommendation to open with an explicit warning whenever
the verdict comes back "suspicious."

**Why RDAP over classic WHOIS:** `domain_lookup.py` uses RDAP, the IETF's
HTTPS/JSON-based successor to port-43 WHOIS — same underlying registrant/
registrar/date data, but no extra binary dependency and no risk of the
sandbox/CI environment having port 43 blocked by a firewall.

**Limitations, honestly:**
- Registrant organization and country are very often privacy-redacted by the
  registrar, so in practice the agent leans almost entirely on registration
  *age* — a domain registered decades ago but sold/repurposed recently would
  still read as a strong green flag under this design.
- The agent's verdict is only as good as what `web_search` (Tavily) surfaces;
  a well-constructed fake company with a passable web presence and a domain
  bought a few years in advance could still pass.
- There's no cross-check against a curated scam-report database (e.g. FTC/
  BBB scam listings) — only general web search and domain age.

## 4. Models used and cost

Extraction and reasoning use two separately configured OpenRouter models
(`OPENROUTER_EXTRACTION_MODEL` / `OPENROUTER_REASONING_MODEL` in
`config.py`), so cheaper/faster models can handle high-volume structured
extraction while a stronger model is reserved for synthesis calls that need
more judgment (market analysis narrative, gap triage, legitimacy verdicts,
fit-score rationale).

One concrete cost-reliability issue worth flagging here: `config.py`'s
*defaults* still point at `google/gemini-2.0-flash-001` and
`anthropic/claude-3.7-sonnet`, both of which were deprecated on OpenRouter
during development — the actual runs used `google/gemini-3.1-flash-lite` and
`anthropic/claude-sonnet-4.6` via the `.env` override instead. The defaults
in code were never updated to match, which is a latent trap for anyone
running this without a `.env` override.

> **TODO:** Add your actual numbers — total OpenRouter spend across dev +
> eval, roughly how many LLM calls that represents, and whether cost pushed
> you toward the flash-tier model for extraction specifically (this is
> exactly the kind of dev-vs-cost tradeoff the assignment asks about).

## 5. Coding agent process for Phase 3

Coding agent used: **Codex (OpenAI)**.

One concrete, code-visible example of an iteration/fix: the README notes
that an early version of Phase 2's schema — combining computed and
LLM-generated fields into one large structured-output call — triggered
OpenRouter's strict-mode "schema too complex" rejection on
`anthropic/claude-sonnet-4.6`. The fix, carried through consistently into
Phase 3, was to keep LLM-facing schemas deliberately narrow (e.g.
`FitScoreNarrative`, `LegitimacyNarrative`, `ResumeAdaptationNarrative` in
`schemas.py`) and merge deterministic fields (scores, skill diffs, domain
lookup data) back in afterward in code, rather than asking the model to
re-emit data that was already computed.

It took roughly **3–5 iterations** to get from Codex's first draft to the
version in the repo. Beyond the schema-complexity fix documented above
(splitting narrow LLM-facing schemas from deterministic computed fields
after `anthropic/claude-sonnet-4.6` rejected an over-large combined schema
in strict mode), a recurring source of iteration was **model reliability
and deprecation churn**, not just application logic: several OpenRouter
model slugs used during development were deprecated mid-project (Gemini
2.0 Flash and Claude 3.7 Sonnet both went away and had to be swapped for
Gemini 3.1 Flash-Lite and Claude Sonnet 4.6), and output quality varied
noticeably between models and even between runs of the same model — some
responses were strong throughout, some were unusable, and some degraded
partway through a single generation (see below).

> **TODO — still needed for full credit on this question:**
> - The actual initial prompt/spec given to Codex to produce the first
>   working version of Phase 3 (a sentence or two — e.g. what you told it
>   to build and which existing files to reuse).
> - Whether, beyond the model-swapping described above, there were
>   Codex-specific *code* issues you had to hand-fix (e.g. did it correctly
>   reuse `extract_job.py` / `company_research.py` / the Phase 1–2 schema
>   patterns on its own, or did you have to point it there explicitly?).

## 6. Other AI tools used during development

Both **ChatGPT** and **Claude** were used throughout Phases 1–3 — for
understanding how each phase should fit together (job posting extraction,
resume parsing, gap analysis, and the Phase 3 application report) and for
working through issues as they came up. Claude was the more consistently
useful of the two for this project.

**One concrete issue observed across both tools, worth noting as a real
before/after:** report quality was sometimes inconsistent *within a single
generation* — for example, a Phase 3 application report would start with a
strong, well-grounded fit assessment, but by the time it reached the
Interview Prep section, the content occasionally lost track of the actual
job. A full-stack developer posting once produced an interview-prep
question that read as though it belonged to a sales role, with no
connection to the actual required skills or responsibilities in the
posting. This had to be caught and corrected rather than trusted at face
value — it's part of why the final design deliberately keeps LLM-facing
schemas narrow and grounds each section's prompt directly in the specific
posting/resume data (see `advisor_content.py`), rather than letting one
large generation carry context across all five report sections.

> **TODO — still needed for full credit on this question:**
> - One example specifically attributable to **ChatGPT** (something it got
>   right, something you had to reject/correct).
> - One example specifically attributable to **Claude** (something it got
>   right, something you had to reject/correct).
> - The current text above describes a shared/general observation across
>   both tools plus the OpenRouter models themselves — the assignment asks
>   for one instance *per tool*, so this still needs to be split out if you
>   can recall which tool produced which specific result.

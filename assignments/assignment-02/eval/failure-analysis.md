# Failure Analysis & Overall Observations

## Failure 1: Legitimacy agent never sees the posting's actual content — only metadata

**What happened:** Run against the deliberately suspicious Brightline Talent
Solutions posting (`eval/legitimacy-check.md`, Case 2), the legitimacy
agent's red flags were entirely about the company's absent web presence. It
never mentioned the posting's request for a SIN, date of birth, and
government ID sent to a personal Gmail address, or the mandatory $350
"equipment kit" payment — both textbook red flags the assignment's own
instructions name explicitly.

**Why it happened:** Traced in the code. `phase3_advisor.py` builds the
`posting_summary` handed to `check_legitimacy()` from only `job_title`,
`company_name`, `location`, `remote_status`, and `salary`; the string
literally contains the placeholder `"contact/how-to-apply not separately
extracted."` The `JobPosting` Pydantic schema (`schemas.py`) has no field
for application instructions, contact method, or PII/payment requests, so
Phase 1's extractor discards that text before the legitimacy agent (Phase 3)
ever runs. The agent only reached the correct "uncertain, don't share PII"
conclusion because the company itself happened to be unverifiable by web
search — a scam that impersonated a real, well-known company (exactly the
"contact email doesn't match the company" scenario the assignment calls
out) would currently pass the company-verification checks while the PII/
payment request sails through completely unexamined.

**What I'd change:** Add a `how_to_apply` / `contact_info` field to
`JobPosting` (contact email, any mention of payment/equipment requests, any
PII explicitly requested) captured during extraction, and pass that raw
text into `check_legitimacy()`'s system prompt so the LLM can flag
PII/payment red flags directly from the posting text — independent of
whatever web search and domain lookup turn up about the company.

## Failure 2: Fit score defaults to a perfect 100/100 when a posting has zero extracted skills

**What happened:** The same Brightline posting — vague by design, with no
named technical skills — extracted 0 required skills and 0 preferred
skills. The deterministic fit scorer then returned **100.0/100, "Strong
fit,"** with a recommendation reading "you should definitely apply." This
sits directly above a legitimacy section warning the user not to trust the
company — a jarring, credibility-undermining contradiction on the same
report.

**Why it happened:** In `fit_scoring.py`'s `_weighted_score()`:
```python
required_ratio = (len(matched_required) / total_required) if total_required else 1.0
preferred_ratio = (len(matched_preferred) / total_preferred) if total_preferred else 1.0
```
When a posting lists zero required or preferred skills, the ratio is
defined to default to `1.0` (100% match) rather than being treated as
"nothing to score." This is a reasonable-looking edge-case default in
isolation, but it collides badly with exactly the kind of posting most
likely to have an empty skill list in practice: vague, generic postings —
which the assignment's own red-flag list names as a fraud signal in its own
right ("the job description is extremely vague or generic").

**What I'd change:** Treat zero total required/preferred skills as
insufficient information for a confident score rather than a perfect match
— e.g., cap the score, flag it as "insufficient posting detail to assess
fit" in the narrative, or weight it toward a neutral/lower default instead
of 100%. At minimum, the fit narrative should be made aware of the
legitimacy verdict so it doesn't independently generate "you should
definitely apply" language for a posting the legitimacy section is actively
warning about.

## Additional weaknesses observed

- **Extraction over-specifies "example" lists into hard requirements.**
  Documented in `eval/extraction-spot-check.md`: postings phrasing a
  requirement as "familiarity with at least one of X/Y/Z" or "e.g., tool A
  or similar" get flattened into individually-required hard skills. Doesn't
  invent false facts, but can make fit scoring read stricter than a posting
  intends.
- **Report rendering drops separators between adjacent skill tags.** In
  `report_html.py`, `_skill_tags()` joins skill `<span>` elements with no
  textual delimiter between them — visual separation exists only via CSS
  margin. Copying the report as plain text (or reading it without the
  stylesheet) runs adjacent skill names together, e.g. "JenkinsKubernetes"
  with no comma or space.

## Overall summary

The system's deterministic components — structured extraction validated
against Pydantic schemas, the skill-overlap fit-scoring math, the
manifest-based re-run/skip logic — are consistent and reproducible, which
the scoring-check's accidental double-run of the Okta posting confirmed
directly (bit-identical score across two runs). The bounded agentic loops
(company research, legitimacy check) reliably stay within their step caps
and degrade gracefully rather than crashing when a tool call fails.

Where the system falls short is at the boundary between "what got
extracted into structured fields" and "what a human reader would actually
notice in the free text" — the legitimacy agent's blindness to the
PII/payment paragraph and the fit scorer's mishandling of an empty skill
list are both instances of the same underlying pattern: information that
exists in the source PDF but has no dedicated schema field gets silently
dropped before it can influence a downstream judgment. That's the single
highest-value fix for a second iteration of this system.

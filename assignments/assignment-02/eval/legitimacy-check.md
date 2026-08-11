# Legitimacy Check

## Case 1: Legitimate posting — IT Operations Practice, FDM Group

**Signals identified by the agent:**
- Domain `fdmgroup.com` registered 1998-11-04 (10,141+ days) via RDAP, registrar Tucows Domains Inc.
- Active LinkedIn company page (`linkedin.com/company/fdm-group`)
- Wikipedia article confirming FDM Group as a well-documented, publicly known company
- Role listed directly on the company's own careers subdomain (`careers.fdmgroup.com`), not only on a third-party board
- Active presence on X/Twitter
- Zero red flags found

**Verdict:** `likely_legitimate`

**Recommendation given:** proceed with confidence, but verify offer details directly through `fdmgroup.com`.

**Do I agree?** Yes. Every green flag cited is independently verifiable and the
right kind of signal (decades-old domain, listed on the company's own careers
page, third-party corroboration) — this is a well-reasoned "legitimate" call.

*(A second legitimate case was also run — Okta, `okta.com` registered 8,095
days, role corroborated on Okta's own careers page — with the same
`likely_legitimate` outcome and comparably solid reasoning. Full run details
are in `eval/scoring-check.md`.)*

## Case 2: Suspicious posting — "Remote Support & Data Entry Specialist," Brightline Talent Solutions

This posting was deliberately constructed (see `postings/new/brightline-remote-support.pdf`)
with several classic scam signals baked into realistic posting language: a
fictional company, an upfront request for SIN/date of birth/government ID
sent to a personal Gmail address, a mandatory $350 "equipment kit" purchase
"reimbursed" later, compensation dramatically above market for a
no-experience role, and a vague description that could describe any company.

**Signals identified by the agent:**
- `domain_lookup` returned no results for any guessed domain
  (`brightlinetalentsolutions.com`, `brightlinetalent.ca`) — no registrable
  domain could be confirmed
- No web presence found for a company matching this exact name — search
  results only surfaced unrelated companies with similar names (Brightline
  Management India, Brightline Financial Canada, Brightline Trains)
- The job title itself flagged as a title "frequently used in job scam
  postings"

**Verdict:** `uncertain` (not `likely_legitimate`, not flagged as outright
`suspicious`)

**Recommendation given:** explicit warning not to submit SSN/SIN, bank
details, or ID copies until the company is independently confirmed to exist;
flagged unsolicited requests for personal/financial info as a serious
warning sign.

**Do I agree?** Partially, and this is the most important finding in the
whole evaluation.

The *outcome* was appropriate — the agent correctly refused to vouch for the
company and told the user not to send personal information, which is the
right behavior for an unverifiable posting. But the *reasoning* is
incomplete in a way that matters: every red flag the agent cites is about
the company's absent web presence. **None of the red flags mention the
posting's actual content** — the upfront request for a SIN, date of birth,
and government ID, or the mandatory $350 payment — even though these are
the two most textbook, unambiguous scam indicators the assignment's own
"Red flags" list calls out by name (PII requested upfront; posting requires
upfront payment/equipment purchases).

**Root cause, traced in the code:** `phase3_advisor.py` builds the
`posting_summary` string passed into `check_legitimacy()` from only
`job_title`, `company_name`, `location`, `remote_status`, and `salary` — the
line literally reads `"contact/how-to-apply not separately extracted."` The
`JobPosting` Pydantic schema (`schemas.py`) has no field at all for
application instructions, contact method, or PII/payment requests, so this
information is discarded during Phase 1/3 extraction before the legitimacy
agent ever sees it. The agent reached the right conclusion here only because
the company itself happened to be unverifiable by web search — a more
carefully faked posting that reused a real company's name (impersonation,
which the assignment explicitly lists as a risk: "contact email domain
doesn't match the company") would sail through this check today, because the
system never looks at how an applicant is actually asked to respond.

This is flagged as the top entry in `eval/failure-analysis.md`.

# Scoring Check

## Posting 1: Software Engineer II, End User Protection (Auth0) — Okta

**Why this fit level was expected:** picked as a posting I expected to be a
**strong fit** going in — a general software engineering role at a company
in a space I'm interested in.

**Score produced:** 40.8/100 — **Stretch**
> "This is a stretch, but worth applying if the role excites you — here's how
> to position yourself around the gaps below."

**Extraction context:** 12 required skills, 2 preferred skills were pulled
from the posting (a security-engineering role under Auth0's "End User
Protection" team — bot detection / credential-stuffing / attack-protection
space), against a resume whose strongest matches are Docker, CI/CD (GitHub
Actions), and general monitoring/cloud work rather than security-specific
tooling.

**Do I agree with the assessment?** Yes — and this is actually the most
useful result in this eval. I went in expecting a strong fit because it's a
"Software Engineer" title at a company I like, but the posting turns out to
be a security-engineering-flavored role (Auth0's attack-protection team),
which the resume doesn't match as closely as a generic SWE posting would.
On reflection the system's 40.8/Stretch call is more accurate than my own
initial assumption — this is a case where the fit scorer caught a mismatch
between a job title's surface framing and its actual required skill set,
which is exactly the kind of judgment error a candidate might make by
skimming a title alone.

**Did it appropriately encourage applying?** Yes — even at 40.8 (below the
50-point "Good fit" threshold), the recommendation explicitly frames it as
"worth applying if the role excites you" rather than discouraging
application, consistent with the assignment's requirement that the system
never simply tell a reasonable match not to apply.

## Posting 2: IT Operations Practice — FDM Group

**Why this fit level was expected:** an entry-level graduate training-program
role with no stated minimum years of experience — expected to be at least a
moderate fit given the candidate's ~8 months of relevant co-op experience.

**Score produced:** 53.3/100 — **Good fit**
> "You meet the core requirements. Apply and lead with your strengths in the
> application."

**Do I agree with the assessment?** Yes. Only 3 required skills were
extracted from this posting (Docker, Jenkins, Kubernetes) and the resume
matches 1 of the 3 (Docker) directly, with adjacent/transferable experience
(GitHub Actions CI/CD, AWS ECS Fargate) for the other two — a reasonable
"Good fit" call for an entry-level program built to train people up on
exactly those tools.

**Did it appropriately encourage applying?** Yes — "Apply and lead with your
strengths" is a direct, unambiguous encouragement to apply, matching the
50–80% band's intended framing.

## Consistency Check

The Okta posting was run through Phase 3 **twice**, roughly 1.5 hours apart
(18:03 and 19:47 in the logs), before the second run was known to be a repeat
— a genuine accidental consistency test rather than a deliberately staged one.

| | Run 1 (18:03) | Run 2 (19:47) |
| :--- | :--- | :--- |
| Fit score | 40.8/100 | 40.8/100 |
| Band | Stretch | Stretch |
| Legitimacy verdict | likely_legitimate (0 red flags) | likely_legitimate (0 red flags) |
| Recommendation wording | "This role appears to be a legitimate posting from Okta, Inc., a well-established publicly traded identity and access management company..." | "This posting appears legitimate. The role is listed directly on Okta's official careers page and corroborated by a reputable third-party job board..." |
| `web_search` queries issued | 6 (research) + 5 (legitimacy) | 6 (research) + 5 (legitimacy) — different query wording each time |

**Result: consistent, and the design explains why.** The fit score is
computed deterministically in code (`fit_scoring.py` — weighted skill
overlap, not an LLM judgment call), so it is expected to be bit-identical
across runs as long as the same posting extraction and resume are used —
and it was (40.8 both times, to one decimal place). The legitimacy verdict
was also consistent in substance (same verdict, same zero-red-flag count),
even though the underlying `web_search` tool calls used different query
phrasing and returned a partially different set of source URLs each run —
the agentic research loop isn't deterministic step-by-step, but it converged
on the same conclusion both times here.

This is an acceptable level of variation: the parts of the system that
*should* be deterministic (the score itself) are, and the parts that are
inherently non-deterministic (LLM-driven research phrasing) still produced
substantively equivalent conclusions rather than a contradictory one. A
genuine reliability concern would be the verdict or score flipping between
runs — that didn't happen here.

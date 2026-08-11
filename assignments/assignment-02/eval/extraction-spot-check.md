# Extraction Spot-Check

Method: for each posting, the original PDF text was read manually (independent of
the extractor) to record expected values, then compared against the corresponding
file in `data/jobs/`.

### Posting: Software Engineer — Ideogram

| Field | Expected (from PDF) | Extracted | Correct? |
| :--- | :--- | :--- | :--- |
| Job title | Software Engineer | Software Engineer | ✅ |
| Company | Ideogram | Ideogram | ✅ |
| Location | Toronto, ON | Toronto, ON | ✅ |
| Remote status | Not mentioned | "not listed" | ✅ |
| Posting age (days) | No date on posting | `null` | ✅ |
| Required skills | React, Python (posting: "We primarily use React and Python") | React, Python, Claude Code, Codex | ⚠️ Partially correct — Claude Code/Codex are given in the posting as *examples* of "AI-native engineering tools (e.g., ... or similar)" used to work faster, not named required technologies. The extractor over-specified a soft expectation into two hard required-skill entries. |
| Preferred skills | OpenAPI, gRPC, Kubernetes, Redis, Memcached, GCP, Bigtable, BigQuery, Spanner, Pub/Sub, Docker, Terraform, Cloudflare, prompt engineering, fine-tuning | Same list | ✅ |
| Experience level | Not specified (no years/seniority stated) | `null` / `null` / `null` | ✅ |
| Education | Bachelor's in CS/Engineering/related or equivalent practical experience | Same | ✅ |
| Salary | Not listed | `null` fields | ✅ |
| Key responsibilities | Build products/infra, work full-stack, optimize backend, ship features, navigate ambiguity, design APIs, explain technical concepts, code review | Matches | ✅ |

### Posting: Junior Software Engineer, Global Payments Engineering — Scotiabank

| Field | Expected (from PDF) | Extracted | Correct? |
| :--- | :--- | :--- | :--- |
| Job title | Junior Software Engineer - Global Payments Engineering | Same | ✅ |
| Company | Scotiabank | Scotiabank | ✅ |
| Location | Toronto, ON | Toronto, ON | ✅ |
| Remote status | Not mentioned | `null` | ⚠️ Correct in meaning, but inconsistent representation vs. Ideogram's `"not listed"` for the same "not stated" case — the schema/prompt allows two different null-ish values for the same situation. |
| Posting age (days) | No date on posting | `null` | ✅ |
| Required skills | "Familiarity with **at least one** of Java, JavaScript, Python"; MySQL/PostgreSQL/MongoDB as examples; RESTful APIs; CI/CD; Git | Java, JavaScript, Python, MySQL, PostgreSQL, MongoDB, RESTful APIs, CI/CD, Git | ⚠️ Partially correct — the posting asks for familiarity with *one* of the three languages, not all three as hard requirements; same "example list" over-specification pattern as the Ideogram posting. |
| Preferred skills | Google Cloud, AWS, Azure, Docker, Kubernetes, Bitbucket, Ansible, Jenkins, Spring, Node.js, Express.js, DB2 | Same list | ✅ |
| Experience level | Seniority "Junior" (from title); no explicit years | Junior / `null` / `null` | ✅ |
| Education | Not stated | `null` | ✅ |
| Salary | Not listed (mentions "competitive rewards package," no figures) | `null` fields | ✅ |
| Key responsibilities | Matches posting's day-to-day list closely | Matches | ✅ |

## Summary

Both extractions correctly captured title, company, location, posting-age handling
(when no date is present), education, salary, experience level, and preferred
skills. The one recurring weakness across both postings is the same failure mode:
**when a posting lists technologies as illustrative examples inside a broader
"familiarity with X" or "e.g." phrase, the extractor treats every named example as
an individually required hard skill**, rather than preserving the "any one of
these" or "illustrative, not exhaustive" framing from the source text. This
doesn't produce factually wrong data (every extracted skill genuinely appears in
the posting), but it does slightly overstate how many required skills a candidate
needs, which could make fit scores look stricter than the posting actually
intends. A secondary, minor issue is inconsistent null representation
(`"not listed"` vs `null`) for the same "field absent from posting" case across
different postings — cosmetic, but worth normalizing to one convention.

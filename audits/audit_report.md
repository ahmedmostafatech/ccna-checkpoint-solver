# CCNA SRWE Checkpoint Answer Bank Audit

Date: 2026-12-20

## Scope and method

Three independent passes reviewed every record in the three checkpoint exams: Modules 7-9 (69), Modules 10-13 (81), and Modules 14-16 (63). Each pass checked the stored options against the embedded source provenance and CCNA SRWE rules. Modules 14-16 received a fresh HTTP 200 fetch and full source comparison. `answers.backup.json` was created before edits.

The configured source paths in `build_answers.py` contain mojibake and do not exist in this workspace. The audits therefore used the existing embedded provenance and, for Modules 14-16, a fresh parse of the exact configured ITExamAnswers URL. No answer was changed without high confidence.

## Corrections applied

### Modules 7-9

- **0 new corrections in this audit.** The prior verified Q15 and Q25 records were preserved. The 12 matching/ordering records without published machine keys remain explicitly unresolved rather than guessed.

### Modules 10-13

- **Q37 -> AAA functional components**
  - Old: no answer mapping.
  - New: `Authorization` -> determines accessible resources/operations; `Authentication` -> proves identity; `Accounting` -> records user activity and access.
  - Reason: direct AAA definition mapping, cross checked against Cisco documentation.

### Modules 14-16

- **0 new corrections in this audit.** All 63 stored textual answers matched the freshly fetched source. Routing rules for longest prefix, administrative distance, static/default/floating routes, fully specified routes, IPv6 link-local next hops, and failover were reviewed.

## Remaining review items

- Modules 7-9: 12 matching or ordering questions have no answer pairs in the published parser output.
- Modules 10-13: Q37 now has a canonical `matching_map`; all 81 questions have answer data.
- Modules 14-16: Q38 and Q62 are matching/ordering items without published pairs. Exhibit/image questions remain dependent on the diagram shown in the exam.

These items were not assigned guessed answers. They need live DOM/image verification if the exam presents them.

## Verification

`answers.backup.json` and `answers.json` are valid JSON. The canonical nested exam records and the flat `questions` records for Q37 agree. The existing offline verification reports 213/213 prompts re-matched (100%).


## Repository cleanup

The earlier audit describes the original workspace. The builder now uses portable `sources/` paths. Published provenance paths were made relative during cleanup; question and answer content was preserved. The temporary backup was removed, raw captures stay local in ignored `audits/images/`, and the active bank is `data/answers.json`.

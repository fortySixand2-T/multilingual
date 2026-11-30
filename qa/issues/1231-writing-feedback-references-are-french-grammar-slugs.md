---
id: 1231
title: Spanish writing feedback corrections cite French grammar ids ("choix-lexical", "accord-sujet-verbe")
severity: medium
area: writing
persona: edge-case-breaker
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. Sign up on the Spanish app (:9101).
2. POST `/assessment/tasks/es-write-a-email-resa/submit` with a valid ~45-word Spanish reservation email (NFC text with correct accents).

## Expected
Each correction's `reference` points at a Spanish grammar/lesson id (or is empty).

## Actual
`corrections[].reference` is `"choix-lexical"` and `"accord-sujet-verbe"` — French-pack grammar slugs that do not exist in Spanish content. Also the `overall` says "to reach B2" for an A1 section-A task.

## Notes
Likely the writing_feedback prompt/reference list is not language-pack aware. If the SPA links `reference` to a lesson it will dead-end.

## Triage
- Explanation: By design: the Spanish writing_grader.md deliberately reuses the fixed grammar-point keys ('keep them exactly as written even though they are not Spanish') and the web UI does not render `reference` (api.ts type only). The 'to reach B2' comment is covered by 1253.
- Against spec: Reference keys are stable identifiers, not display text.
- Verdict: rejected
- Rationale: Rejected as working as designed (no learner-visible effect). The B2 wording for an A1 learner is tracked in 1253.

## Critic
- Challenge: A French slug in the reference could dead-end a link.
- Holds up? Rejection holds: web does not render reference (verified per PM; api.ts type only), grammar keys are stable identifiers deliberately reused. 'to reach B2' belongs to 1253. Closed.
- Final verdict: rejected

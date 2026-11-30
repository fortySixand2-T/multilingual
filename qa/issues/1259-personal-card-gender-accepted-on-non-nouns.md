---
id: 1259
title: POST /vocab/personal accepts a gender on verbs/adverbs/adjectives (correr = masculine)
severity: low
area: other
persona: edge-case-breaker
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, signed in. POST `/vocab/personal` `{"fr":"correr","en":"to run","pos":"verb","gender":"m"}`.
2. Also `{"fr":"rápido","en":"fast","pos":"adjective","gender":"mf"}`.
3. GET `/vocab/personal`.

## Expected
Gender is only meaningful for nouns; a verb/adverb/interjection with gender `m` is rejected (422) or the gender is dropped.

## Actual
200; the stored card is `{"fr":"correr","pos":"verb","gender":"m"}` and renders (and feeds `/vocab/forms`, which receives `meta.gender`) as a masculine verb. The 1235 fix closed the value sets but not the pos/gender combination.

## Notes
Also: `pos`/`gender` of `null` returns a raw pydantic 422 list (two literal_error entries) rather than treating null as unset.

## Triage
- Explanation: `AddBody` (personal_api.py) validates gender and pos as independent closed sets (1235 fix) with no cross-check, so verb+m is stored. The null -> raw pydantic 422 part is standard FastAPI validation of a non-nullable field and is not a defect.
- Against spec: Spec: gender is for nouns only (enrich.md says so).
- Verdict: validated
- Rationale: Low: cheap model validator (drop or 422 gender when pos is set and not noun). Only the pos/gender combination is validated; null handling rejected.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: 48ce1a7: AddBody model validator rejects a gender on a non-noun pos (app/content/personal_api.py).

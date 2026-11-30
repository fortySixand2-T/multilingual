---
id: 1284
title: Adding "cuándo" after "cuando" silently returns the old card and drops the new meaning
severity: low
area: srs
persona: exam-crammer
status: deferred
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app: POST /vocab/personal {"fr":"cuando","en":"when"} -> added true, key uv:cuando.
2. POST /vocab/personal {"fr":"cuándo","en":"when? (question)"}.

## Expected
Either a distinct card (cuándo is the interrogative) or a response that tells the user the word already exists and that the meaning was not saved.

## Actual
200 with the existing cuando card (en "when"), added false, review_seeded false. The entered meaning "when? (question)" is dropped with no message. The 1230 fix only separated ñ (año/ano, pena/peña now distinct); the cuando/cuándo half of the original report is unchanged, as are qué/que, él/el, sí/si, más/mas.

## Notes
Lower severity than 1230 because the accent variants are often the same lemma, but the silent drop of the user's gloss is the same UX problem.

## Triage
- Explanation: Personal card keys use slugify, which folds accents (only ñ kept distinct, 1230), so cuando/cuándo share `uv:cuando`; the response returns `added:false`, signalling an existing card.
- Against spec: 1230 deliberately limited the fix to ñ; accent-variant collisions are accepted so typing without accents finds the card.
- Verdict: deferred
- Rationale: Low: silent loss of the user's gloss is a UX nit; revisit by showing the existing card's meaning when added is false.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: deferred

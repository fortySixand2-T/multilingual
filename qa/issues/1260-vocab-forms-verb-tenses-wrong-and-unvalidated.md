---
id: 1260
title: /vocab/forms verb table labels "pretérito_indefinido" but shows perfect/pluperfect forms; reflexive pronoun dropped
severity: medium
area: other
persona: edge-case-breaker
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, signed in. POST `/vocab/forms` with `{"card_key":"es_tener"}`, `{"card_key":"es_levantarse"}`, `{"card_key":"uv:correr"}` (after adding correr as a personal verb), `{"card_key":"es_ir"}`.

## Expected
Four tenses as prompted: presente, pretérito indefinido (tuve / me levanté / corrí / fui), futuro, imperfecto; reflexives keep `me`.

## Actual
- tener: `pretérito_indefinido` = "yo he tenido" (perfecto; correct is "yo tuve")
- correr: `pretérito_indefinido` = "yo he corrido" (correct "yo corrí")
- levantarse: `pretérito_indefinido` = "yo había levantado", `futuro` = "yo levantaré" (no `me`; correct "yo me levanté", "yo me levantaré")
- ir/pedir/dormir are right, so it is intermittent, and the output is cached forever per user once wrong (`cached:true` on repeat).
- Labels are raw snake_case ("pretérito_indefinido") while adjective labels are English ("masculine"/"feminine"), and the adjective form has no plural.

## Notes
Learner-facing wrong conjugations for the most irregular verbs, cached permanently, with no validation against the Wiktionary conjugation table the pack already ships (app/content/conjugation.py has present forms). At minimum validate the shape (indefinido must not start with "he/había") and normalize labels. Model quality aside, the missing validation/caching of bad output is the app problem.

## Triage
- Explanation: `generate_forms` (app/content/forms.py) takes the LLM's JSON as is; `tidy_forms` returns early for Spanish (`lexis.tidy_forms` false, the rules are French grammar), so there is no shape validation, no label normalisation (model emitted 'pretérito_indefinido' though the prompt says 'pretérito indefinido'), and bad output is cached per card. conjugation.py already has Wiktionary forms that could override.
- Against spec: Spec: forms are 'key inflected forms' reference data; wrong conjugations of irregular verbs are learner-facing errors.
- Verdict: validated
- Rationale: Wrong, permanently cached conjugations of irregular verbs (tener/correr/levantarse) teach errors. Fix: Spanish tidy rules (label underscores -> spaces, reject indefinido starting he/había, keep reflexive pronoun) or source tenses from conjugation.py. Underlying 7B variance is not the bug; the missing validation is. Overlaps 1300 (labels).

## Critic
- Challenge: Model variance on a 7B is not an app bug; deck is a reference only.
- Holds up? Yes. Reproduced: es_tener pretérito_indefinido = 'yo he tenido', cached:false then cached forever. Missing validation of shape and permanent cache is the app defect; conjugation.py data exists to override.
- Final verdict: validated

Fix: d67fa34: Spanish tidy_forms (app/content/forms.py): underscore labels to spaces, drop compound-tense forms (he/había), keep the reflexive pronoun; applied on read so cached rows are corrected. Dropped tenses are not regenerated.

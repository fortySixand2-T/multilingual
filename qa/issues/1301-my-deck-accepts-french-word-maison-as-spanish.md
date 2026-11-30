---
id: 1301
title: My deck lookup accepts French "maison" as a Spanish noun with a gender badge
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, My deck, type "maison", press Enter. Wait ~10 s.

## Expected
"Not a Spanish word" / "Did you mean casa?" style message, nothing offered to add.

## Actual
Result card "maison (fe)", IPA "/maɪson/" (French-style), meaning "house" pre-filled, and an "Add to my deck" button. The learner can save a French word into a Spanish deck. Gender mark "(fe)" is a French-app convention; Spanish learners usually expect "(f)".

## Notes
Probably model fallback for words missing from the lexicon (see H2). Also "(fe)" label comes from web/src/VocabWord.tsx shared with French.

## Triage
- Explanation: Same root cause as 1258 (lookup fallback to LLM, no Spanish check), seen through the UI. The '(fe)' mark is VocabWord.tsx's shared MARK table (`f: "(fe)"`, French convention).
- Against spec: Spec: as 1258.
- Verdict: validated
- Rationale: Duplicate of 1258 for the main defect; fix once there. Secondary: Spanish gender mark should read '(f)' rather than '(fe)' (small UI tweak, only if the mark table can be language-specific cheaply).

## Critic
- Challenge: Duplicate of 1258; '(fe)' is a French convention but harmless.
- Holds up? Yes as a duplicate: fix once under 1258. The '(fe)' tweak is optional, only if the mark table is cheaply per-language; otherwise drop it.
- Final verdict: validated

Fix: Duplicate of 1258; see 6eb0d1e.

---
id: 1251
title: Footer credits French "Lexique 3" on every Spanish screen
severity: low
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Open any screen of the Spanish app (Path footer, lesson, vocab, My deck).

## Expected
Credit only sources actually used for Spanish (Wiktionary), or a language-appropriate one.

## Actual
Footer on every page: "Word meanings adapted and shortened from Wiktionary; word gender and frequency from Lexique 3. Both are licensed CC BY-SA 4.0." Lexique 3 is a French-only lexicon; Spanish has no lexicon (known), so the credit is false for Spanish.

## Notes
web/src/Credits.tsx is hardcoded.

## Triage
- Explanation: web/src/Credits.tsx hardcodes the Wiktionary + Lexique 3 notice for every language; Spanish has no Lexique data (known).
- Against spec: Attribution must be accurate; a false source credit is a licensing-notice defect.
- Verdict: validated
- Rationale: Low: incorrect credit on every Spanish page. Fix: make the credit language-aware.

## Critic
- Challenge: Footer is cosmetic.
- Holds up? Yes: it states a false source (Lexique 3 is French-only) on every Spanish page, a licensing-notice accuracy defect. Fix: language-aware credit via the pack; French keeps the current text and Credits.test.tsx for French must still pass.
- Final verdict: validated

Fix: Credits.tsx omits the Lexique 3 credit when /health reports has_lexicon false (web/src/Credits.tsx, app/api/health.py, language.tsx). Test: Credits.test.tsx.

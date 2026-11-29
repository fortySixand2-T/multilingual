---
id: 1196
title: Spanish vocab-review extraction prompt still shows a French example word ("mot")
severity: low
area: speech
persona: returning-learner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Read `app/speech/vocab_review.py` `_extract_system`: the JSON format instruction is hardcoded `{"words": ["mot", ...]}`. It is used unchanged for Spanish (profile `vocab_extract`).

## Expected
The prompt example uses the pack language ("palabra") or no language-specific word.

## Actual
A French word is shown as the format example in a Spanish prompt, which can bias a 7B model toward French lemmas or French output. Related French-only text is still in the module docstrings and the `/speech/session/{id}/vocab-review` docstring ("French words").

## Notes
Not observable from the API directly; low severity, found by reading the prompt. Likely contributes to empty review results together with 1194.

## Triage
- Explanation: `_extract_system` hardcodes the French example `["mot", ...]` and is used unchanged for Spanish (app/speech/vocab_review.py:48).
- Against spec: Language-pack parity (brand/prompt leakage was fixed elsewhere); unspecified for this prompt.
- Verdict: validated
- Rationale: Low: possible bias toward French lemmas for a small model; trivial fix. Fix together with 1194.

## Critic
- Challenge: Trivial, low severity, no observable effect.
- Holds up? Yes only as a one-line change bundled with 1194 (use a neutral or pack-language example). Do not make it a separate change.
- Final verdict: validated

Fix: vocab_review._extract_system example is now neutral ("word"), docstrings no longer say French (app/speech/vocab_review.py, app/speech/api.py), bundled with 1194.

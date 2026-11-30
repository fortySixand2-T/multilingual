---
id: 1215
title: match_pairs exercises with identical English on two rows (waste, way)
severity: low
area: content
persona: exam-crammer
status: done
found: 2026-11-29
---

## Steps to reproduce
1. GET /content/lessons/es-environnement-b1-02 -> exercise e5 pairs: el reciclaje/recycling, el residuo/waste, el desperdicio/waste.
2. GET /content/lessons/es-ideas-b1-03 -> e1: la manera/way, el modo/way.
3. In the UI pick "el residuo" and then either "waste" tile.

## Expected
Each right-hand option is unique, or either duplicate matches.

## Actual
Two identical "waste" tiles (two identical "way" tiles). Matching compares the value so it happens to work, but the learner cannot tell which tile is which and the Check may mark the first pick done while leaving an indistinguishable leftover. Found by sweeping all 440 match_pairs exercises; only these 2 have the problem.

## Notes
Content fix: use distinct glosses ("waste (rubbish)" / "waste (squandering)").

## Triage
- Explanation: Two match_pairs exercises (es-environnement-b1-02 e5, es-ideas-b1-03 e1) have identical right-hand text for two rows, so tiles are indistinguishable.
- Against spec: Content quality rule: each answer option must be unambiguous.
- Verdict: validated
- Rationale: Low: confusing but two items only; fix by disambiguating the English (e.g. 'waste (rubbish)' vs 'waste (squandering)').

## Critic
- Challenge: Matching works by value, only 2 of 440 exercises.
- Holds up? Yes, cheap and real: two indistinguishable tiles. Content-only fix (distinct glosses), update any tests tied to those strings.
- Final verdict: validated

Fix: distinct glosses in content-es/b1/lessons/es-environnement-b1-02.yaml and es-ideas-b1-03.yaml; new scripts/check_content.py rule flags duplicate right-hand text (test in tests/test_content_invariants.py).

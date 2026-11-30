---
id: 1230
title: My deck card key strips accents, so "ano" silently returns the "año" card (and cuando/cuándo collide)
severity: medium
area: srs
persona: edge-case-breaker
status: done
found: 2026-11-29
---

## Steps to reproduce
1. On the Spanish app (:9101) sign up and POST `/vocab/personal` with `{"fr":"año","en":"year"}` -> 200, `card_key":"uv:ano"`, `added:true`.
2. POST `/vocab/personal` with `{"fr":"ano","en":"anus"}`.
3. Same with `cuando` ("when") then `cuándo` ("when?").

## Expected
Distinct words get distinct cards, or the user is told the word already exists in a different spelling. In Spanish ñ vs n changes the meaning (año/ano, pena/peña, cana/caña).

## Actual
Step 2 returns 200 with the existing `año`/"year" card, `added:false`, `review_seeded:false` — the user's "ano"/"anus" meaning is silently dropped and the response shows the wrong word. Same for cuándo -> returns the `cuando` card.

## Notes
The `uv:` slug is accent-folded (`uv:el_nandu_que` for "el ñandú ¿qué?"). Related to French-era 1191 (re-adding says added), but here the words are different.

## Triage
- Explanation: The personal-card key (`uv:` + accent-stripped lowercase) folds ñ->n and á->a, so año/ano and cuando/cuándo collide; the POST returns the existing card with added:false and silently drops the new meaning.
- Against spec: Accent folding was designed for French; in Spanish ñ and tildes change meaning.
- Verdict: validated
- Rationale: Medium: silent data loss / wrong card returned in My deck. Fix: key must preserve ñ (and ideally tonic accents) for es.

## Critic
- Challenge: Slug is deliberately ASCII-folded and shared with content ids/import_anki; changing slugify globally would orphan existing keys. cuando/cuándo are arguably the same lexeme.
- Holds up? Yes, but narrowly: año/ano and pena/peña are different words and the POST silently returns the wrong card. Fix only ñ (do not strip the tilde on n, e.g. map ñ to a distinct char before NFD folding); leave tonic-accent folding alone, so existing French keys are unchanged (French has no ñ). Existing uv:ano keys for año would stay as is; acceptable.
- Final verdict: validated

Fix: personal.slugify spells ñ as 'nh' before accent folding (año -> uv:anho); other accents and French keys unchanged (app/content/personal.py). Test: tests/test_personal_vocab.py.

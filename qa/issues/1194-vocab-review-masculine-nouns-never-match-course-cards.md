---
id: 1194
title: Speaking vocab-review can never suggest masculine/plural Spanish nouns (French-only article stripping)
severity: medium
area: speech
persona: returning-learner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app. GET /content/vocab?level=a1 shows noun cards store the article in `fr`: "el abogado", "el abuelo", "el actor", "la abeja", "la alfombra" (257 of 461 A1 cards begin with an article).
2. The extraction prompt (app/speech/vocab_review.py `_extract_system`) tells the model to reply with nouns "WITHOUT article", e.g. "abogado".
3. Offline check: `from app.speech.vocab_review import _norm`; `_norm("el abogado")` returns `'el abogado'`, `_norm("abogado")` returns `'abogado'`, but `_norm("la abeja")` returns `'abeja'`. `_ARTICLES` only lists French articles (le, la, les, un, une, des, du, l', ...); Spanish el / los / las / una / unos / unas are not stripped.
4. Hold a Spanish speaking session using these words (e.g. "Mi abuelo es abogado y mi abuela es actriz. Tienen una alfombra y una abeja"), then POST /speech/session/<id>/vocab-review.

## Expected
Words the learner used that exist as course cards (el abogado, el abuelo, ...) come back as `candidates`.

## Actual
Masculine (el) and plural nouns can never match: the card key normalises to "el abogado" while the model's lemma is "abogado". Feminine "la X" cards match only by accident of the French "la " entry. In my runs (3 sessions) `candidates` and `new_words` were always `[]`. New-words tier is off with no lexicon (known), so after this bug the end-of-conversation review is effectively empty for Spanish.

## Notes
Same `_norm`/`_ARTICLES` is used by `resolve_to_vocab`, `resolve_new_words`, `find_content_match`. Needs per-language article list in the language pack. Also the docstrings/`_fits_article` assume French `article_gender`.

## Triage
- Explanation: Confirmed in code: `_ARTICLES` in app/speech/vocab_review.py lists only French articles, so `_norm('el abogado')` keeps 'el '; the extractor is told to return nouns without article, so masculine/plural cards never match. 'la X' matches only via the French 'la ' entry.
- Against spec: Speaking->SRS vocab review loop is a shipped feature; must work per language.
- Verdict: validated
- Rationale: Medium: the end-of-conversation review is effectively empty for Spanish. Fix: per-language article list from the language pack.

## Critic
- Challenge: Speaking vocab-review is a shipped loop; _ARTICLES is demonstrably French-only so el/los/las/una cards never match. Real, not tampering.
- Holds up? Yes. Fix: per-language article list from the pack; French list/behavior must stay identical (default).
- Final verdict: validated

Fix: vocab_review._norm strips the pack's `review_articles` (new LanguagePack field; French list moved there verbatim, Spanish el/la/los/las/un/una/unos/unas/lo) in app/lang/__init__.py + app/speech/vocab_review.py. Tests: tests/test_lang_backend.py.

---
id: 1262
title: Lookup accepts HTML/punctuation as a headword; "<script>" and "123abc" give the misleading error "no letters"
severity: low
area: other
persona: edge-case-breaker
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, signed in. POST `/vocab/personal/preview` with `{"word":"<b>casa</b>!!"}`.
2. POST the same endpoint with `{"word":"<script>alert(1)</script>"}` and `{"word":"123abc"}`.

## Expected
Markup/punctuation stripped or rejected with a clear message; the headword never carries tags.

## Actual
1. 200 `{"fr":"<b>casa</b>!!","en":"house","ipa":"bekasa βara be!"}` — the markup is kept as the headword, with garbage IPA, and a durable shared lookup is stored under slug `b_casa_b`.
2. 422 `"word has no letters to make a card from"` although both strings contain letters (the message is wrong; the real reason is the input is not a single word).

## Notes
React escapes on render so this is not XSS, but the cached lookup is shared across users and the audio/IPA are junk.

## Triage
- Explanation: Word validators only require 1-80 chars + NFKC; `fold_slug` strips markup for the cache key (b_casa_b) but the headword kept is the typed string; the 'no letters' 422 is raised from EmptyLemmaError in wrong cases. Cached row is shared across users.
- Against spec: Spec: headword should be a word; unspecified for markup.
- Verdict: validated
- Rationale: Low: reject words containing characters other than letters, spaces, hyphen, apostrophe, period with a clear message; prevents shared-cache junk. Not XSS (React escapes).

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: 48ce1a7: lookup Word validator allows letters, space, hyphen, apostrophe, period only, with a clear 422 (app/content/personal_api.py).

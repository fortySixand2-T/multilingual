---
id: 1302
title: Reloading or bookmarking a deck page (/vocab/<level>/<group>/<name>) shows raw {"detail":"Not Found"}
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Open Vocab, tap "A1 · irregular verbs" (URL /vocab/a1/verbs/irregular), or "B1 · Consumo" (/vocab/b1/tcf/consumo).
2. Reload the page, or paste the URL in a new tab.
(curl -H 'accept: text/html' confirms: HTTP 404 application/json for these; /my-deck, /exam, /vocab/a1/food return the SPA with 200.)

## Expected
The SPA loads and shows the deck.

## Actual
Browser shows black page with {"detail":"Not Found"}. A phone user refreshing a deck is dumped out of the app with no way back except editing the URL.

## Notes
Three-segment /vocab/... paths seem to collide with API routes of the same prefix and miss the SPA fallback.

## Triage
- Explanation: app/main.py `_spa_prefix_collisions` exempts only `vocab/<a>/<b>` (two segments) from the API-prefix 404. SPA routes in web/src/App.tsx `/vocab/:level/verbs/:group` and `/vocab/:level/tcf/:topic` have three segments, so `/vocab/a1/verbs/irregular` hits the `vocab` API prefix and returns JSON 404. Reproduced: curl -H 'accept: text/html' -> 404 application/json. Regression of the QA #740 pattern; affects French too (shared code).
- Against spec: Spec: deep links must load the SPA (QA #740).
- Verdict: validated
- Rationale: Reload/bookmark of any verbs or topic deck dumps the user to raw JSON. Fix: add `^vocab/[^/]+/verbs/[^/]+$` and `^vocab/[^/]+/tcf/[^/]+$` (or derive from App.tsx) to the carve-out list, plus a test.

## Critic
- Challenge: Could be dismissed as an edge: who reloads a deck?
- Holds up? Yes. Reproduced: /vocab/a1/verbs/irregular and /vocab/b1/tcf/consumo return 404 application/json with accept text/html, while /vocab/a1/food returns the SPA. Reload/bookmark on a phone is common; carve-out regexes match App.tsx routes. Affects French too (shared code), but the fix is additive and safe.
- Final verdict: validated

Fix: app/main.py: SPA carve-out for vocab/<level>/(verbs|tcf)/<x>.

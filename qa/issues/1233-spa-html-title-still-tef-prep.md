---
id: 1233
title: Spanish app browser tab title is "TEF Prep" (static index.html), not "DELE Prep"
severity: low
area: web
persona: edge-case-breaker
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. `curl -s http://127.0.0.1:9101/ | grep -i "<title"`; or open the app and look at the tab / bookmark / history title. Also `<html lang="en">`.

## Expected
`/health` reports `brand: "DELE Prep"`; the tab title should match (at least after SPA boot) and not mention TEF.

## Actual
`<title>TEF Prep</title>` is served by the Spanish instance.

## Notes
Brand from the language pack (commit 30f81bd) reaches the UI but not the static HTML.

## Triage
- Explanation: web/index.html has a static `<title>TEF Prep</title>`; the recent brand-from-language-pack change (30f81bd) did not set document.title from /health brand.
- Against spec: Brand should come from the language pack.
- Verdict: validated
- Rationale: Low: wrong tab/bookmark title on the Spanish app. Fix: set document.title from the brand after boot.

## Critic
- Challenge: The curl shows <title>TEF Prep</title>.
- Holds up? Overturn: web/src/language.tsx line 35 already sets document.title = h.language.ui.brand after /health (commit 30f81bd), and it is present in the served bundle (document.title=l.language.ui.brand). The issue itself says 'at least after SPA boot', which is met. The static index.html is only the pre-boot/default (French) title and curl cannot see the runtime title. No change needed (do not make index.html per-language).
- Final verdict: rejected

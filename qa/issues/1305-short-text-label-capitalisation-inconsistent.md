---
id: 1305
title: "Short-Text" vs "Short-text" capitalisation differs between Deck header and Decks/Comprehension
severity: low
area: web
persona: absolute-beginner
status: deferred
found: 2026-11-30
---

## Steps to reproduce
1. B1 level: Vocab list heading reads "Short-text topics"; Read & Listen heading "Short-text reading".
2. Open B1 · Consumo deck.

## Expected
Same casing everywhere.

## Actual
Deck header reads "1 / 20 · Short-Text · Consumo" (title-cased by CSS). No TCF/TEF/CLB text was seen on these screens, only the casing differs. At A1 Read & Listen the Short-text group is correctly absent.

## Triage
- Explanation: Deck header uses CSS capitalisation of the tag, so 'Short-text' renders 'Short-Text'.
- Against spec: Unspecified.
- Verdict: deferred
- Rationale: Trivial cosmetic; no learner impact. Fold into any nearby UI touch.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: deferred

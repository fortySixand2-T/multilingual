---
id: 1282
title: Typed answer check rejects decomposed accents (NFD) and a space before the final period
severity: low
area: web
persona: exam-crammer
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Open lesson es-people-01 exercise e7 (translate, answer "¿Cómo se llama usted?"), or es-weather-01 e2 ("Hace frío.").
2. Type "Hace frío ." (space before the period) and Check.
3. Type the e7 answer with a decomposed accent (o + U+0301, as produced by some IMEs, dictation and paste from PDFs): "Co\u0301mo se llama usted".

## Expected
Both accepted; the 1213 fix made closing punctuation optional and the check already forgives a space before ? ! : ;.

## Actual
Rejected (verified by running the norm() from web/src/screens/Lesson.tsx in node: norm("Hace frío .") !== norm("Hace frío."), and the NFD input does not equal the NFC key). The regex strips the trailing period after the trim, leaving a trailing space, and the norm never calls .normalize("NFC").

## Notes
Fix idea: trim again after stripping trailing punctuation (or strip \s*[.?!]+$), and normalize both sides to NFC. Accent-only typos (1214) are a separate deferred item.

## Triage
- Explanation: `norm` in web/src/screens/Lesson.tsx trims before stripping the trailing [.?!]+, leaving a trailing space for 'frío .', and never NFC-normalises. Read the code: matches the report.
- Against spec: Spec: 1213 made closing punctuation optional; intent is lenient typed checks.
- Verdict: validated
- Rationale: Low but cheap and learner-facing: add `.normalize('NFC')` and trim after punctuation strip.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: web/src/screens/Lesson.tsx norm(): NFC and trim after stripping closing punctuation.

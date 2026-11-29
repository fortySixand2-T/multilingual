---
id: 1214
title: Typed answer missing only an accent gets a generic 'Not quite' with no hint
severity: low
area: content
persona: exam-crammer
status: deferred
found: 2026-11-29
---

## Steps to reproduce
1. Lesson es-greetings-01 style translate/listen_type (e.g. key "buenos días" or "inversión extranjera"). Type the correct words without the accent: "buenos dias".
2. Press Check.

## Expected
Either accept accentless input, or tell the learner the only problem is the accent (132 typed keys across A1-B2 differ from the accentless form).

## Actual
"Not quite - keep going." plus the answer; the lesson counts it wrong (hurts the pass threshold 8/10) with no note that spelling accents were the only issue. Learners who type quickly without accents are penalised silently.

## Notes
Design may be deliberate (accents matter in Spanish), so this is about feedback. web/src/screens/Lesson.tsx norm().

## Triage
- Explanation: Accents are significant in Spanish orthography (and are graded in DELE writing); `norm()` compares accent-exact on purpose, and the generic 'Not quite' is the same feedback as any wrong answer.
- Against spec: Strict accent matching is not contradicted by the plan; a targeted 'only the accent is missing' hint is an enhancement, not a defect.
- Verdict: deferred
- Rationale: Deferred: real UX improvement (accent-only hint, maybe not counted wrong), but a design decision for the owner; do not silently accept accentless input.

## Critic
- Challenge: Accents are significant in Spanish and DELE writing grades them; accepting accentless input would be wrong, and a hint is an enhancement.
- Holds up? Yes, no change now. Owner design call.
- Final verdict: deferred

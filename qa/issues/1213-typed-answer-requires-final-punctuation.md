---
id: 1213
title: Typed Spanish answers fail if the final . ? ! is omitted (only the opening ¿ ¡ are optional)
severity: low
area: content
persona: exam-crammer
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Open lesson es-people-01 (A1), exercise e7 (translate), key "¿Cómo se llama usted?" (accept list also has punctuation). Or es-weather-01.e2 ("Hace frío."), es-adjectives-a2-01.e8, es-verbs-a2-04.e7 ("¡No te muevas!").
2. Type the correct sentence without the closing punctuation, e.g. "como se llama usted" style but with accent: "Cómo se llama usted".

## Expected
Correct sentence accepted; the app already treats ¿ ¡ as optional because keyboards lack them, so end punctuation should be equally optional.

## Actual
Rejected ("Not quite - keep going."). Sweep over all 212 lessons: 26 typed keys/accept entries (A1 and A2) change under the web norm() when trailing punctuation is dropped, i.e. are rejected. Lesson.tsx norm() strips only ¿ and ¡ (and spaces before ? ! : ;), not trailing . ? !.

## Notes
web/src/screens/Lesson.tsx lines 9-12.

## Triage
- Explanation: Lesson.tsx `norm()` strips only opening marks and spaces before ? ! : ; but not trailing . ? !, so a correct answer without closing punctuation is rejected (26 typed keys A1/A2).
- Against spec: The app already makes the opening marks optional because keyboards lack them; the closing mark is the same kind of non-lexical punctuation.
- Verdict: validated
- Rationale: Low-medium: correct answers marked wrong, counting against the 8/10 pass threshold. Fix: strip trailing sentence punctuation in norm().

## Critic
- Challenge: Accent/punctuation strictness could be deliberate, and norm() is shared with French. But the app already waives opening marks for keyboard reasons, and the closing mark is non-lexical; correct answers are counted wrong against the 8/10 threshold (26 keys).
- Holds up? Yes. Fix: also strip trailing . ? ! in norm() applied to both typed answer and key. Keep it minimal and symmetric; French exercises become only more lenient on trailing punctuation (acceptable); if wanting zero French change, gate on language.
- Final verdict: validated

Fix: Lesson.tsx norm() strips a trailing . ? ! on both typed answer and key (web/src/screens/Lesson.tsx); test in Lesson.test.tsx. French is only more lenient on closing punctuation.

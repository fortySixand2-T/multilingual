---
id: 1256
title: Mock record inputs clip the "correct" placeholder to "correc"
severity: low
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Mock > any DELE mock; look at Reading/Listening "correct / total" boxes.

## Expected
Full placeholder visible.

## Actual
First box shows "correc" with the last letter cut off (desktop 1470px).

## Notes
Probably shared with French app; cosmetic.

## Triage
- Explanation: CSS width of the record input is too narrow for the 'correct' placeholder at desktop width.
- Against spec: Cosmetic; visual reproduction from tester evidence (not re-rendered).
- Verdict: validated
- Rationale: Low: clipped placeholder. Widen the input.

## Critic
- Challenge: Cosmetic, shared with French.
- Holds up? Yes, trivial: 80px input with 'correct' placeholder at desktop clips (inline width:80 in Exam.tsx lines 310-316). Widening is harmless to French.
- Final verdict: validated

Fix: record inputs widened from 80 to 96px in web/src/screens/Exam.tsx.

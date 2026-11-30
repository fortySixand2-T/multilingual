---
id: 1281
title: Readiness says "On target" and a "Band 7 goal" after a bare-minimum A1 DELE pass; Band scale never explained
severity: medium
area: web
persona: exam-crammer
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, new account. POST /exam/start {"blueprint_id":"es-dele-a1-2"}.
2. Record reading 15/25 (correct 15 total 25), listening 15/25, writing score 15, speaking score 15; POST /exam/<id>/finish -> total 60, passed true.
3. GET /exam/readiness (or open Learn > Readiness).
4. Start and finish a second DELE A1 mock with every section 0, then GET /exam/readiness again.

## Expected
Readiness for a DELE learner reads in DELE terms (points /25, level A1/A2...), and a bare pass of an A1 mock is not celebrated as hitting a CLB-style 7 goal; a 0/100 latest mock should not leave the headline unchanged.

## Actual
Step 3: per_skill all best 7, overall 7, target_met true, target_clb 7. Readiness.tsx renders "On target - overall Band 7" and "toward the Band 7 goal" with a party emoji. Nothing says what a Band is (DELE has /25 points and CEFR levels, not bands 1-12), and 15/25 is just the minimum pass.
Step 4: attempts 2, trend [7,1] per skill, but overall still 7 and target_met still true because only the best is used; the learner sees "On target" right after scoring 0/100.

## Notes
band_from_points maps 15/25 to 7 by design (1254 fix); the remaining gap is the copy and the best-of aggregation for Spanish. Consider showing per-skill points and the DELE pass rule instead of the Band 7 target, or at least an explanation and the most recent score alongside.

## Triage
- Explanation: `/exam/readiness` (app/exam/api.py ~328-386) maps points via band_from_points (15/25 -> 7 by design, 1254) and uses the best score per skill, so one pass keeps target_met true after a later 0. Readiness.tsx hard-codes 'Band 7 goal' / 'On target' copy for every language.
- Against spec: Spec: best-of is deliberate ('demonstrated ability', mirrors aggregate_report). DELE has /25 points and CEFR levels, not bands.
- Verdict: validated
- Rationale: Narrowed: the best-of aggregation is by design, but Spanish readiness copy ('Band 7', party emoji after a bare minimum pass, band never explained) is misleading. Scope: DELE wording (points /25, pass rule, show latest alongside best). Also covers the unexplained 'Band 4 = A2' in 1304.

## Critic
- Challenge: Best-of is by design; Band is the app's internal scale; 15/25 is a legitimate pass.
- Holds up? Yes, narrowed as PM scoped: best-of stays, but 'On target - Band 7' and a party emoji after a minimum A1 pass, with band unexplained, misleads DELE learners. Copy-only fix (points /25, pass rule, show latest next to best).
- Final verdict: validated

Fix: 7b22ae5 (web/src/screens/Readiness.tsx): DELE copy explains the Band scale and 15/25 pass, no on-target verdict or emoji.

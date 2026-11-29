---
id: 1210
title: Spanish level-practice mock reports a CLB profile and says 'not an official TEF result'
severity: medium
area: exam
persona: exam-crammer
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. Sign up on the Spanish app (:9101), log in.
2. POST /exam/start {"blueprint_id":"es-b2-mock-1"} (any es-mock-N / es-aN-mock-N / es-bN-mock-N; format "tef").
3. POST /exam/{id}/section for reading {correct:4,total:5}, listening {correct:3,total:4}, writing {clb_estimate:8}, speaking {clb_estimate:9}; POST /exam/{id}/finish.
4. Also open Mock exam in the SPA: the section says "TEF-style sections using B2 material · CLB estimate", the in-exam hint "Finish for your CLB estimate.", the button "Finish & see CLB report", and the result headline "CLB 7", per-skill "CLB 8".

## Expected
A Spanish/DELE candidate sees Spanish-exam wording (DELE-style level estimate, e.g. A1-B2 band or points), no Canadian TEF/CLB framing.

## Actual
Report payload: {"per_skill":{"reading":8,...},"overall":7,"target_met":true,"note":"Estimate only — not an official TEF result."}. The UI headline is "CLB 7". All 17 non-DELE Spanish mocks (3 A1, 3 A2, 5 B1, 4 B2, plus es-mock-1..3) are format "tef" and use this report. Same exam is stored in /exam/history with the TEF note.

## Notes
app/exam/clb.py (note string, target_met >= 7), web/src/screens/Exam.tsx lines ~107, 128, 170, 336, 350. The note is hard-coded, not language-pack driven. (Not re-filing the known 'B1 single-paper sets use exam: tcf'.)

## Triage
- Explanation: DUPLICATE of 1252 (canonical for all CLB/TEF user-facing wording on the Spanish app). Cause: es-mock-N blueprints are `format: tef`, so app/exam/clb.py emits CLB per_skill and the 'not an official TEF result' note.
- Against spec: See 1252.
- Verdict: rejected
- Rationale: Duplicate; track in 1252 (note the report payload/note in app/exam/clb.py and /exam/history are in scope there).

## Critic
- Challenge: n/a
- Holds up? Agree: duplicate of 1252. Closed.
- Final verdict: rejected

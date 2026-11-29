---
id: 1253
title: Writing feedback gives an A1 beginner "CLB 7 ≈ B2 — target reached 🎯"
severity: high
area: writing
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app, A1. Write > "Responder a una invitación".
2. Submit a 44-word simple answer with a few missing accents/¿ (e.g. "A que hora es la fiesta?").
3. Wait about 50 s for grading.

## Expected
Level feedback in DELE/CEFR terms appropriate to an A1 task; not praise implying B2.

## Actual
Result card: "Estimated level CLB 7 ≈ B2 — target reached 🎯", rubric 8/7/6/7 out of 10, and Overall text ends "Improve agreement and punctuation for a B2 level". Corrections list was good (invitacion→invitación, ¿A qué hora...?). Grading also took roughly 50 s with only a "Grading…" label.

## Notes
CLB estimate wired to the French scale; misleading to a beginner. Latency may be box load from parallel testers.

## Triage
- Explanation: The grader prompt defines 7 = B2 as 'the target' and the UI renders 'CLB 7 ≈ B2 - target reached', so an A1 task scored 7 is shown as B2 attainment; overall text also says 'for a B2 level'. Distinct from 1252: it is the scale/target semantics and prompt calibration, not just the label. The 50 s grading wait is slow-model latency (not triaged here).
- Against spec: Feedback should be level-appropriate; a beginner told 'B2, target reached' is misleading and affects readiness.
- Verdict: validated
- Rationale: High: overclaims proficiency to a beginner; grade relative to the task level or drop the 'target reached' banner for non-B2 tasks.

## Critic
- Challenge: Scale semantics are a design choice and the 50 s wait is box load.
- Holds up? Yes: telling an A1 learner 'B2, target reached' is a false proficiency claim. Narrow fix: for the Spanish pack drop the 'target reached' banner/B2 claim (or show a task-level band), and stop the es prompt saying 'for a B2 level' for an A1 task. Do not chase the latency. French prompt and UI unchanged. Coordinate with 1252 (same UI strings).
- Final verdict: validated

Fix: Spanish result shows 'Band N ≈ <CEFR>' without the 'target reached' banner (web/src/screens/WritingTask.tsx, goal_label empty for es); es grader prompt no longer calls 7/B2 the target nor says 'for a B2 level'.

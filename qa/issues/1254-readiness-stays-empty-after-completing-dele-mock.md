---
id: 1254
title: Readiness still says "Finish a mock exam" after finishing a DELE A1 mock
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app A1. Mock > DELE A1 examen 1. Record Reading 20/25, Listening 18/25, Writing 15/25, Speaking 12/25 and click "Finish & see DELE result" (shows 65 / 100 Pass).
2. Open Learn > Readiness.

## Expected
Per-skill readiness reflecting the mock just taken.

## Actual
"Finish a mock exam to see your per-skill CLB estimate and where to focus." /exam/readiness returns attempts:0, per_skill:{}, overall:null. Since the Spanish Mock tab leads with DELE diploma mocks, Readiness can never populate for a learner who only does those.

## Notes
Readiness appears to read only the TEF-style clb_report attempts.

## Triage
- Explanation: CANONICAL for readiness. app/exam/api.py readiness drops attempts with report format in DIPLOMAS (comment: 'Diploma points aren't CLB bands'), and Spanish's lead mocks are DELE diplomas, so Readiness never populates for them.
- Against spec: Readiness is meant to show per-skill status after finishing a mock (plan); excluding diplomas was a French-era choice.
- Verdict: validated
- Rationale: Medium: the Spanish Readiness screen is dead for DELE-only crammers. Fix: include diploma attempts (points per skill, or normalized %).

## Critic
- Challenge: Excluding diplomas from readiness was an explicit French-era design (points are not CLB bands).
- Holds up? Yes: the Spanish Mock tab leads with DELE diplomas, so Readiness is dead for DELE-only learners. Fix: include diploma attempts (e.g. per-skill points normalised to %), but for French DELF/DALF behavior must not change, so gate on the Spanish pack or keep the French filter. Absorbs 1212.
- Final verdict: validated

Fix: new LanguagePack.readiness_counts_diplomas (true for es): /exam/readiness converts diploma points to a band (clb.band_from_points, 15/25 -> 7); French still ignores diplomas (app/exam/api.py, app/exam/clb.py). Test: tests/test_exam.py.

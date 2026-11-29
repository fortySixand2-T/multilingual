---
id: 1252
title: CLB / TEF / Canada wording shown on Spanish Exam, Readiness, Writing, Board screens
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app, A1. Open Mock: under "Level practice" the subtitle reads "TEF-style sections using A1 material · CLB estimate".
2. Open Readiness (Learn > Readiness): "Finish a mock exam to see your per-skill CLB estimate and where to focus."
3. Open Write: subtitle "Write a response and get rubric feedback with a CLB estimate."; tasks are labelled "Section A · short response" / "Section B · argumentative" (TEF Expression ecrite terms).
4. Open Group board: "Everyone pulling toward CLB 7 together."
5. Speaking topics are tagged "Section A" / "Section B".

## Expected
DELE wording (niveau/Tarea, DELE score) or neutral copy; no Canadian CLB / TEF references for a DELE learner.

## Actual
CLB/TEF strings appear on all four screens above; a total beginner has no idea what CLB 7 means (and CLB is a Canadian French-exam scale, not CEFR/DELE).

## Notes
Language pack already swaps brand; these strings are still hardcoded in the SPA/API (target_clb 7 in /exam/readiness).

## Triage
- Explanation: CANONICAL for all CLB/TEF wording on the Spanish app (absorbs 1210, 1211, 1232). Strings are hardcoded in the SPA (Mock, Readiness, Write, Board) and the backend (`_TARGET_CLB=7`, clb.py note, `format: tef` for es-mock-*). Note the Spanish writing grader's 1-12 band is internally named clb_estimate.
- Against spec: The pack now owns brand/wording; CLB 7 is a Canadian French-immigration goal and not meaningful for DELE learners. Known exclusions (B1 `exam: tcf`, no C1/C2) do not cover this.
- Verdict: validated
- Rationale: Medium: Spanish learners see a Canadian scale and 'official TEF' notices on core screens. Fix: language-pack strings for scale/goal/disclaimer; keep numeric band internally if desired.

## Critic
- Challenge: Huge scope (SPA + backend), CLB is just an internal band name, 'Section A/B' is neutral enough, and the underlying 1-12 band works.
- Holds up? Holds only if narrowed. Scope for the dev-fixer: user-visible copy only on Spanish (Mock subtitle/hint/button/result headline, Readiness copy and CLB 7 goal, Write subtitle, Board tagline, the 'not an official TEF result' note) driven by the language pack; keep field names (clb_estimate, target_clb, per_skill) and French copy byte-identical. Do not rename blueprint format 'tef', do not touch 'Section A/B' labels, do not rework scoring. Readiness population is 1254, not this.
- Final verdict: validated

Fix: user-visible CLB/TEF copy comes from new pack ui keys exam/scale/estimate/goal_label (app/lang/__init__.py); used in Exam, Readiness, Writing, WritingTask, GroupBoard screens and the aggregate_report note (app/exam/clb.py). Field names, 'Section A/B' and the tef blueprint format unchanged; French copy identical. Test: test_lang_backend.py.

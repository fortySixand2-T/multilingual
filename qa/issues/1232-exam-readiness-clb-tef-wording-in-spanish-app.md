---
id: 1232
title: Exam finish/readiness payloads speak TEF/CLB in the Spanish app ("target_clb":7, "not an official TEF result")
severity: low
area: exam
persona: edge-case-breaker
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app (:9101), new user. GET `/exam/readiness` -> `"target_clb":7`.
2. POST `/exam/start` `{"blueprint_id":"es-mock-1"}`; post four sections (e.g. reading correct 3/3, listening 1/3, writing clb_estimate 7, speaking clb_estimate 4); POST `/exam/1/finish`.

## Expected
Spanish-pack wording and scale (DELE / CEFR), not Canadian CLB/TEF.

## Actual
Finish returns `"note":"Estimate only — not an official TEF result."`; per_skill values are CLB numbers; readiness exposes `target_clb`. `/exam/blueprints` also reports `"format":"tef"` for `es-mock-1..3`. If the SPA renders these, a Spanish learner sees TEF/CLB.

## Notes
May overlap with H1/H5 UI findings from other testers; API-level evidence here.

## Triage
- Explanation: DUPLICATE of 1252 (payload side: `target_clb`, 'not an official TEF result', format 'tef').
- Against spec: See 1252.
- Verdict: rejected
- Rationale: Duplicate of 1252.

## Critic
- Challenge: n/a
- Holds up? Agree: duplicate of 1252. Closed.
- Final verdict: rejected

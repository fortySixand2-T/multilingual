---
id: 1211
title: Readiness page on Spanish app is all TEF/CLB 7 wording
severity: medium
area: exam
persona: exam-crammer
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. On the Spanish app GET /exam/readiness (returns "target_clb":7), then open the Readiness screen in the SPA.

## Expected
Spanish-app copy relating to DELE (or neutral), with no Canadian CLB 7 immigration goal.

## Actual
Empty state: "Finish a mock exam to see your per-skill CLB estimate and where to focus." Populated: "best CLB per skill toward the CLB 7 goal. Estimate only, not an official TEF result.", "Overall CLB n / 7", "On target - overall CLB 7". API always sends target_clb 7.

## Notes
web/src/screens/Readiness.tsx lines 5-6, 32, 46-52, 73; app/exam/api.py _TARGET_CLB = 7.

## Triage
- Explanation: DUPLICATE of 1252. `_TARGET_CLB = 7` is hardcoded in app/exam/api.py and the Readiness screen copy is static CLB text.
- Against spec: See 1252.
- Verdict: rejected
- Rationale: Duplicate of 1252.

## Critic
- Challenge: n/a
- Holds up? Agree: duplicate of 1252 (copy) and 1254 (empty readiness). Closed.
- Final verdict: rejected

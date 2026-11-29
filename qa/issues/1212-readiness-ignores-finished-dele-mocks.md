---
id: 1212
title: Readiness stays empty after finishing a DELE mock (only TEF-format mocks count)
severity: medium
area: exam
persona: exam-crammer
status: rejected
found: 2026-11-29
---

## Steps to reproduce
1. New Spanish account. POST /exam/start {"blueprint_id":"es-dele-a1-1"}.
2. Record sections: reading {correct:9,total:12}, listening {correct:10,total:11}, writing {score:20}, speaking {score:18}; POST /exam/{id}/finish -> report total 79.5/100, passed true.
3. GET /exam/readiness.

## Expected
Some readiness view of the finished DELE attempt (per-skill points, weakest skill, trend), since a crammer on the Spanish app mostly takes the DELE mocks.

## Actual
{"attempts":0,"per_skill":{},"overall":null,"target_met":false,"weakest_skill":null,"target_clb":7}. The Readiness screen keeps saying "Finish a mock exam..." right after a mock was finished. Score history in /exam/history does show the attempt.

## Notes
app/exam/api.py ~line 351 comment: 'readiness tracks the TEF/CLB mocks only'. Equally affects French DELF, but on the Spanish app it covers the headline exam type.

## Triage
- Explanation: DUPLICATE of 1254 (canonical; same cause, 1254 has the UI evidence). app/exam/api.py readiness filters out attempts whose report format is in DIPLOMAS, so finished DELE mocks never count.
- Against spec: See 1254.
- Verdict: rejected
- Rationale: Duplicate of 1254.

## Critic
- Challenge: n/a
- Holds up? Agree: duplicate of 1254. Closed.
- Final verdict: rejected

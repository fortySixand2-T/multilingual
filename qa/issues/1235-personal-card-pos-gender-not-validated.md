---
id: 1235
title: POST /vocab/personal accepts arbitrary pos/gender values ("zzz", "q") and stores them
severity: low
area: srs
persona: edge-case-breaker
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app, authenticated. POST `/vocab/personal` `{"fr":"x","en":"y","pos":"zzz","gender":"q"}`.

## Expected
422 for values outside the allowed set (noun/verb/..., m/f/"").

## Actual
200; card stored with `"gender":"q","pos":"zzz"` and returned by GET `/vocab/personal`.

## Notes
Gender badge in the UI would render garbage. Single-letter "x"/"y" words also accepted.

## Triage
- Explanation: /vocab/personal accepts free-text pos/gender with no enum validation.
- Against spec: Unspecified; input hardening.
- Verdict: deferred
- Rationale: Deferred: own-data only, not reachable from the UI, no learner impact; fold into a general validation pass if touched.

## Critic
- Challenge: Own-data only, UI cannot send those values.
- Holds up? Agree, no change.
- Final verdict: deferred

## Resolution
- 2026-11-29: AddBody.pos/gender are closed Literal sets; test_add_rejects_unknown_pos_and_gender.

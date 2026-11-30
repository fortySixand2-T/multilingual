---
id: 1234
title: POST /speech/opener accepts unknown level (c1) and French-looking topic ids and stores a turn each time
severity: low
area: speech
persona: edge-case-breaker
status: wontfix
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app (:9101), authenticated. POST `/speech/opener` with `{}`, `{"level":"c1"}`, `{"level":"a1","topic":"fr-xyz"}`.

## Expected
Defaults or 422/404 for an unsupported level / unknown topic (`/content/path?level=c1` returns 404 "no content for level").

## Actual
All three return 200 with the identical generic opener and each creates a new turn (turn_id 18, 19, 20), visible in `/speech/history`, so junk requests pollute history and spend TTS.

## Notes
Level and topic are not validated against the pack.

## Triage
- Explanation: speech_opener ignores unknown level/topic and falls back to the generic opener, creating a turn each time; same behaviour as the French app.
- Against spec: Unspecified; input hardening.
- Verdict: deferred
- Rationale: Deferred: self-inflicted by an authenticated user via raw API, no learner path produces it (UI offers valid levels only). Low priority hardening.

## Critic
- Challenge: Open to raw API only; same as French; UI offers valid levels.
- Holds up? Agree, no change.
- Final verdict: deferred

## Resolution
- 2026-11-29: by design. The opener has no `level` field (the JSON body was ignored) and an unknown topic deliberately falls back to a free conversation, as /speech/turn documents.

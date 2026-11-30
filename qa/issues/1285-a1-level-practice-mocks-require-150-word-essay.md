---
id: 1285
title: A1 level-practice mocks end with a 150-250 word argumentative essay (Section B) for a beginner
severity: low
area: exam
persona: exam-crammer
status: done
found: 2026-11-30
---

## Steps to reproduce
1. POST /exam/start {"blueprint_id":"es-mock-1"} (also es-mock-2, es-mock-3); read the writing section: writing_task_ids es-write-a-invite + es-write-b-opinion (mock 2: es-write-b-city-country, mock 3: es-write-b-seasons).
2. GET /assessment/tasks/es-write-b-opinion: min_words 150, max_words 250, prompt asks to give and justify an opinion with concrete examples.

## Expected
The A1 mock's writing section (listed as "Practica de nivel - A1", DELE-style) is achievable at A1; the DELE A1 mocks in the same list (b5da3e6) correctly use two short tasks of 20-60 and 40-100 words.

## Actual
The A1 level-practice mocks inherit the TEF Section B shape: 150-250 words of argumentative Spanish, with 20-60 word form tasks only in the DELE mocks. A true beginner cannot meet min_words, so the section cannot be meaningfully self-scored, and the writing time limit is 3600 s vs 1500 s for the DELE A1 mock.

## Notes
Content/design: swap the Section B task in the A1 level-practice mocks for a second short task (form or note), as done for the DELE A1 mocks. A2-B2 mocks are unaffected.

## Triage
- Explanation: Blueprints es-mock-1..3 reuse a TEF-shaped Section B task (150-250 words, es-write-b-*) while DELE A1 mocks (b5da3e6) use two short tasks. Verified from the task descriptions in the report.
- Against spec: Spec: A1 learner-level practice should be achievable at A1.
- Verdict: validated
- Rationale: Low content/design fix: use a short second task for A1 level-practice mocks.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: content-es/a1/exam/es-mock-1..3.yaml: second writing task is a short Section A task, 1500 s.

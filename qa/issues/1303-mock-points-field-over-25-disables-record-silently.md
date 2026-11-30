---
id: 1303
title: Mock exam "Record" silently disables when points exceed /25, no message
severity: low
area: web
persona: absolute-beginner
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Mock > DELE A1 examen 1. In the Writing card type 30 in "points" (/25).
2. Press the greyed Record button.

## Expected
A hint such as "Enter a number from 0 to 25".

## Actual
Button stays grey and nothing happens or is explained; same for the Reading/Listening correct/total pair. Also the whole mock page is Spanish-only ("Tarea 1 – Presentación personal…", "each prueba /25") with no English gloss, and Writing says "Task 1/Task 2" while Speaking says "Tarea" — mixed wording for a beginner.

## Triage
- Explanation: Mock page Record button disabled by input validation with no message (per the reporter; not independently reproduced in the browser). Spanish-only 'Tarea' wording is intentional exam language.
- Against spec: Spec: unspecified.
- Verdict: validated
- Rationale: Low UX: add an inline hint for out-of-range numbers. The Spanish-only/mixed Task/Tarea wording is not actioned.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: web/src/screens/Exam.tsx: inline hint when points are out of range or total is 0.

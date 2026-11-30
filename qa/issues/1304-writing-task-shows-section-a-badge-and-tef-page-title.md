---
id: 1304
title: DELE A1 writing task shows a "Section A" TEF-style badge; browser title/loader says "TEF Prep"
severity: low
area: web
persona: absolute-beginner
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Mock > DELE A1 examen 1 > Writing "Task 1" (opens /writing/es-write-a1-form-course in a new tab). Note the title chip.
2. curl http://127.0.0.1:9101/ and read <title>.

## Expected
DELE wording only ("Tarea 1"); tab title "DELE Prep" from first paint.

## Actual
The task header carries a "Section A" pill (a TEF Expression écrite concept; Writing list also uses "Section A · short response"). The static index.html <title> is "TEF Prep" until JS swaps it, so a new tab briefly reads "TEF Prep". Result screen shows "Estimated level Band 4 ≈ A2" — "Band 4" is unexplained jargon for an A1 beginner and does not map to DELE.

## Notes
web/src/screens/WritingTask.tsx:56, Writing.tsx:8, web/index.html:6.

## Triage
- Explanation: web/src/screens/WritingTask.tsx:56 renders `Section {task.section}` for every task; web/index.html:6 has static `<title>TEF Prep</title>` (verified both).
- Against spec: Spec: Spanish app should use DELE wording.
- Verdict: validated
- Rationale: Low: hide/replace the Section pill for Spanish and set the initial title per language. 'Band 4' jargon is tracked under 1281.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: app/main.py shell title from the pack brand; WritingTask.tsx/Writing.tsx drop the TEF Section wording for Spanish.

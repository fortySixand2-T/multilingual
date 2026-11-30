---
id: 1283
title: Path lists two different A1 lessons with the identical title "Places in town"
severity: low
area: content
persona: exam-crammer
status: done
found: 2026-11-30
---

## Steps to reproduce
1. GET /content/path?level=a1 (or open Learn at A1).
2. Look at lesson_titles: es-directions-02 and es-places-01 are both "Places in town". They sit in different units ("City & directions" and "Places in town").

## Expected
Each lesson has a distinguishable title (e.g. es-directions-02 about asking where places are).

## Actual
Two rows with the same text, so a learner cannot tell them apart in the Path or in lesson history. Introduced by the 1250 title fix; all other levels have unique titles.

## Notes
Content-only: retitle one of them in content-es/a1/lessons/.

## Triage
- Explanation: content-es/a1/lessons/es-directions-02.yaml and es-places-01.yaml both have title 'Places in town' (verified).
- Against spec: Spec: unspecified; titles distinguish lessons in Path.
- Verdict: validated
- Rationale: Low content fix: retitle es-directions-02 (e.g. 'Where is it? (hay)').

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: content-es/a1/lessons/es-directions-02.yaml retitled 'Where is it?'.

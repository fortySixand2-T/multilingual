---
id: 1250
title: Spanish Path shows raw lesson slugs ("Es Greetings 01", "Es Couleurs 01") as lesson titles
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Sign up on the Spanish app (http://127.0.0.1:9101), land on Learn, level A1.
2. Read the lesson rows under each unit.

## Expected
Readable titles, e.g. "Saying hello" (the lesson screen itself titles es-greetings-01 "Saying hello").

## Actual
Every row is a prettified id: "Es Greetings 01", "Es Cafe 01", "Es Politeness 02", "Es Couleurs 01", "Es Corps 01" (French slugs), "Es Food 04", "Es Time Words 01". The "Es" prefix is the language-pack id prefix leaking into UI. Beginner sees a list of identical-looking "Es ..." rows with no hint of content.

## Notes
web/src/screens/Path.tsx uses prettyLesson(lessonId); /content/path returns ids only for lessons. French ids have no prefix so look fine. Some slugs are French words (couleurs, corps).

## Triage
- Explanation: Path.tsx `prettyLesson(lessonId)` title-cases the id instead of using the lesson title, so Spanish rows read 'Es Greetings 01', 'Es Couleurs 01'. (The API's /content/path returns only lesson ids; titles exist on the lesson endpoint.)
- Against spec: A Path should show readable lesson titles; the 'Es' prefix is the pack id leaking.
- Verdict: validated
- Rationale: Medium: a beginner sees an opaque list of 'Es ...' rows. Fix: return/use lesson titles (or at minimum strip the pack prefix). Separate root cause from 1216 (ids).

## Critic
- Challenge: Path.tsx prettyLesson is shared with French, whose ids look fine.
- Holds up? Yes: Spanish beginners see opaque 'Es Greetings 01' rows. Fix: show the real lesson title if the path payload carries it, or minimally strip the pack id prefix; French output must be identical (no prefix there so stripping is a no-op).
- Final verdict: validated

Fix: /content/path returns lesson_titles for packs with an id prefix (empty for French) and Path.tsx shows them (app/content/api.py, web/src/screens/Path.tsx, api.ts). Tests: test_progress.py, Path.test.tsx.

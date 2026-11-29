---
id: 1193
title: Writing grader scores a task written entirely in French or English as 7-9/10 with no wrong-language flag
severity: high
area: writing
persona: returning-learner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app (http://127.0.0.1:9101), sign up and log in.
2. POST /assessment/tasks/es-write-a-email-resa/submit with a 58+ word body written entirely in French ("Bonjour, je voudrais réserver une table pour samedi soir à vingt heures. Nous sommes quatre personnes ... Cordialement, Anne Dupont").
3. Repeat with the same email written entirely in English ("Hello, I would like to book a table for Saturday evening ...").

## Expected
The DELE writing task is graded as Spanish. Text in another language should score very low on task_fulfillment/vocabulary/grammar (or be rejected with a clear "write in Spanish" message), and `overall` should say it is not in Spanish.

## Actual
French submission: clb_estimate 7, scores 8/7/6/7, `corrections: []`, overall "The response is clear and fulfills the task well." (the comment even says it "misses 'la reserva'" without noticing the language).
English submission: clb_estimate 7, scores 9/8/7/8, overall "Clear and well-written; uses the target vocabulary effectively."
Both are persisted as normal graded submissions (and presumably award streak/XP).

## Notes
`app/assessment/prompts/es/writing_grader.md` has no rule about a wrong-language submission. A cheap fix is a prompt rule (score all criteria <=2 and say so) and/or a server-side language sanity check. A learner who accidentally keeps a French/English keyboard habit, or a French-app user who switches app, gets false high scores and a wrong readiness signal.

## Triage
- Explanation: `app/assessment/prompts/es/writing_grader.md` has no wrong-language rule and no server-side language check exists, so the LLM grades the content/task and ignores the language.
- Against spec: Spec: writing is graded as the target language (DELE rubric). Not a known limitation.
- Verdict: validated
- Rationale: High: false 7-9/10 scores, streak/XP and readiness signal for non-Spanish text. Fix: prompt rule (all criteria <=2, say 'not Spanish') plus a cheap server-side check.

## Critic
- Challenge: Could be seen as LLM-quality noise on a 7B model. But the grader prompt has no wrong-language rule at all, and French/English text scoring 7-9 with streak/XP is a plain false signal.
- Holds up? Yes. Fix scope: add a rule to the Spanish writing_grader.md only (French prompt untouched). A server-side check only if it is a few lines (stopword ratio); the prompt rule alone is acceptable since a 7B model may not obey it.
- Final verdict: validated

Fix: es writing_grader.md gains a wrong-language rule (all criteria 0-2, band 1, say 'not in Spanish'); prompt-only, French untouched. Test: tests/test_lang_backend.py.

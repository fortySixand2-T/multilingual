---
id: 1280
title: Round 066 fix for 1193 does not hold: French and English essays still graded as normal Spanish writing
severity: high
area: writing
persona: exam-crammer
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app (:9101), sign up, log in.
2. POST /assessment/tasks/es-write-a-email-resa/submit with a 55-word email written entirely in French ("Bonjour, je voudrais réserver une table pour samedi soir à vingt heures ... Cordialement, Anne Dupont").
3. Repeat with the same email entirely in English ("Hello, I would like to book a table for Saturday evening ...").

## Expected
Per 1193 (status done): wrong-language text scores 0-2 on every criterion, band 1, and the overall says it is not in Spanish.

## Actual
French: clb_estimate 5, criteria 6/7/6/5, corrections [], overall "The response is clear and addresses the task well. Improve vocabulary use and grammar to reach B1."
English: clb_estimate 7, criteria 9/8/7/8, 1 correction, overall "Clear and well-structured message with good use of target vocabulary."
Both persisted as normal graded submissions (and count for streak/XP). Same behaviour as the original 1193 repro.

## Notes
The 1193 fix was prompt-only (es writing_grader.md) and the 7B model ignores it. A deterministic guard (cheap language check on the submission, e.g. share of Spanish function words or stopword ratio, before or after the LLM call; reject or force band 1) would make the fix real. Not a generic 7B-quality item: the 1193 acceptance criterion is unmet.

## Triage
- Explanation: Fix for 1193 (78f25f5) was a prompt-only rule in es/writing_grader.md; the 7B grader ignores it. No server-side language check exists in app/assessment/grader.py. The reporter's French/English repros match the original 1193 repro.
- Against spec: Spec: 1193 acceptance (done) states wrong-language text scores 0-2, band 1. Criterion unmet.
- Verdict: validated
- Rationale: High: false 5-9/10 scores, streak/XP and readiness for non-Spanish text. Fix: deterministic guard (Spanish stopword/function-word ratio) in the grader pipeline, forcing band 1 and a 'not in Spanish' overall. Regression of an item previously marked done.

## Critic
- Challenge: Grader is an LLM; wrong-language is one more 7B quirk, and my re-run gave clb 3 with vocab 0.
- Holds up? Yes, though weaker: my French rerun scored clb 3 but still task 4/5 and coherence 5 with no 'not Spanish' verdict; behaviour is nondeterministic, and 1193's done criterion (0-2 all criteria, band 1) is unmet. A deterministic stopword guard is the only reliable fix; keep it small.
- Final verdict: validated

Fix: 03d68be: deterministic wrong-language guard in WritingGrader.grade (app/assessment/grader.py, lexicon.known_share): band 1, zero scores, no model call.

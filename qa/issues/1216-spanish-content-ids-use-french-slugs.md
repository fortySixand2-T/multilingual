---
id: 1216
title: Spanish lessons and sets keep French slugs in their ids and URLs
severity: low
area: content
persona: exam-crammer
status: deferred
found: 2026-11-29
---

## Steps to reproduce
1. GET /comprehension/sets?level=a1 and /content/path?level=b1 on the Spanish app.

## Expected
Spanish-language ids (or neutral).

## Actual
Ids such as es-listen-a1-au-musee, es-listen-a1-a-la-terrasse, es-listen-a1-bonjour-et-au-revoir, es-read-a1-a-la-ferme, es-read-a2-notre-nouvelle-maison, es-read-b1-salle-urgence, es-environnement-b1-02. They appear in URLs and in the exam payloads. Cosmetic leftover from porting French sources; title fields are Spanish.

## Triage
- Explanation: Spanish ids were ported from French slugs (es-listen-a1-au-musee...). Ids are keys in progress/DB rows and URLs; titles are Spanish.
- Against spec: Cosmetic, user-visible only in URLs; known French port artefact.
- Verdict: deferred
- Rationale: Deferred: renaming ids needs a migration of progress rows for no learner benefit. Canonical for 1257 (duplicate). Visible-title problem is separate, see 1250.

## Critic
- Challenge: Ids are DB keys and URLs; renaming needs a progress migration for zero learner benefit.
- Holds up? Yes, no change.
- Final verdict: deferred

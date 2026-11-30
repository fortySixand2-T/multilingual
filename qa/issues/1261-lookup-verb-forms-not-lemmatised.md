---
id: 1261
title: Lookup of inflected verb forms (fui, tengo, pidió) returns a bare gloss with no lemma, while noun plurals resolve to the lemma
severity: low
area: other
persona: edge-case-breaker
status: deferred
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app, signed in. POST `/vocab/personal/preview` for `fui`, `tengo`, `pidió`, `hablamos`; compare `gatos`, `mujeres`, `lápices`, `niñas`.

## Expected
Inflected verbs resolve like nouns do: lemma (ir/ser, tener, pedir, hablar) and a lemma gloss ("to go / to be"), or at least a note of the infinitive.

## Actual
- `fui` -> `{"fr":"fui","en":"was","pos":"verb"}` (no mention of ir; also "was" is only one of two lemmas)
- `tengo` -> "have", `pidió` -> "asked", `hablamos` -> "we speak"; each takes 2-3 s (LLM) and is stored under the inflected form, while `gatos`/`lápices` instantly return the lemma.
A learner adding these gets a card for a conjugated form with no route to the infinitive.

## Notes
Also inconsistent gender: `niño` -> gender m, but `nino` (accentless) -> "el niño", gender "mf".

## Triage
- Explanation: Verb-form lookup falls to the LLM; `lexicon.singular` only reverses noun plurals. Lemmatising conjugated forms needs an inverse of conjugation.py data. niño/nino gender difference is a separate accentless-input quirk.
- Against spec: Unspecified; plural-noun lemma resolution (1164 analogue) was scoped to nouns.
- Verdict: deferred
- Rationale: Low: a card for 'fui' is a legitimate word the learner typed. Defer until the lemma/inverse-conjugation index exists; revisit if the learners ask.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: deferred

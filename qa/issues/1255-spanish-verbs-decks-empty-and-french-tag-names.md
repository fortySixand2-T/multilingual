---
id: 1255
title: Vocab: all 8 Verbs decks have 0 cards (dead click); B2 deck names are French; "TCF topics" section
severity: medium
area: web
persona: absolute-beginner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app > Learn > Vocab.
2. Verbs section lists "A1 · regular verbs 0 cards", irregular, and the same for A2, B1, B2. Click "a1 · regular verbs".
3. Scroll to B2 section and TCF section.

## Expected
Verbs decks contain cards or are hidden; deck names in Spanish/English.

## Actual
- All eight Verbs tiles say "0 cards"; clicking opens a card saying "No cards in \"regular verbs\"." with Back to decks.
- B2 decks are French words: Actualite, Alimentation, Economie, Environnement, Histoire, Sante, Societe, Verbes, Ville... (not Spanish, not English; other levels use English tags).
- Section headed "TCF topics — The key words of each TCF reading set" (B1 Consumo, Trámites...). TCF is a French exam.
- Verbs card section subtitle promises "flip a card for its present tense".

## Notes
Tag names come from content-es B2 yaml tags.

## Triage
- Explanation: Decks.tsx counts cards by `c.verb_group`, which Spanish cards lack (no lexicon/verb data), so all eight Verbs tiles show 0 cards and open an empty deck; B2 tag names are French slugs. The 'TCF topics' heading is the known B1 `exam: tcf` limitation and is excluded.
- Against spec: Empty decks and false subtitles ('flip a card for its present tense') are dead UI; the TCF part is known.
- Verdict: validated
- Rationale: Medium: dead clicks. Fix: hide Verbs section when empty (or populate verb_group) and translate B2 tags. Excluding the TCF label.

## Critic
- Challenge: Decks.tsx is shared; French has verb_group data; the TCF heading is a known B1 exam:tcf limitation.
- Holds up? Yes for the dead click: eight Verbs tiles with 0 cards and a false 'flip for present tense' subtitle. Fix: hide the Verbs section when no card has a verb_group (French unaffected as it has them). B2 tag names (verbes, societe, sante, ...) are French slugs in content-es/b2/vocab: translate the displayed names (rename tags to English like A1/A2) as content-only if cheap; exclude the TCF heading.
- Final verdict: validated

Fix: Decks.tsx hides the Verbs section when no card has a verb_group; B2 tag names renamed to English in content-es/b2/vocab/*.yaml (TCF heading left as a known limitation). Test: Decks.test.tsx.

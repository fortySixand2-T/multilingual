---
id: 1258
title: My deck lookup accepts French words (maison, fromage) and returns Spanish-looking cards for them
severity: medium
area: other
persona: edge-case-breaker
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Spanish app (:9101), signed in. POST `/vocab/personal/preview` with `{"word":"maison"}`, then `{"word":"fromage"}`, then `{"word":"bonjour"}`.
2. Optionally POST `/vocab/personal` with the returned fr/en to store it.

## Expected
Words that are not Spanish are rejected with the "Couldn't find a meaning" 422 (as `bonjour` and `asdfgh` are).

## Actual
- `maison` -> 200 `{"fr":"maison","en":"house","pos":"noun","gender":"f","ipa":"maɪson","gender_source":"table"}`
- `fromage` -> 200 `{"en":"cheese","pos":"noun","gender":"","ipa":"fɾomaxe"}` (IPA is Piper reading French as Spanish)
- `bonjour` -> 422 (inconsistent with the two above)
The learner can add French words as Spanish vocabulary, with a fake gender and a nonsense IPA/audio, into the SRS queue. The lookup fallback (not in lexicon -> LLM) does not check the word is Spanish.

## Notes
Lexicon miss falls back to the model; no language/lexicon check. Gender source "table" for maison suggests a Spanish table matched or the model guessed.

## Triage
- Explanation: `/vocab/personal/preview` -> `_lookup` -> `fresh_lookup` -> `enrich()`: a word absent from the dictionary/lexicon goes to the LLM (`prompts/es/enrich.md`), and whatever gloss comes back is stored; nothing checks the headword is a Spanish word (lexicon.known / frequency). Reproduced on :9101: maison -> 200 noun f 'house' ipa maɪson, bonjour -> 422.
- Against spec: Spec: My deck is for Spanish vocabulary; unspecified for non-words, but the 422 'Couldn't find a meaning' path exists precisely for non-words.
- Verdict: validated
- Rationale: Learner can add French words (with fake gender, junk IPA/audio) to a Spanish SRS deck, and the junk is cached for all users. Fix: when the dictionary/lexicon misses and the lexicon does not know the word (and the model did not respell it to a known word), return not-found; verify no regression for legitimate rare words. Same root cause as 1301.

## Critic
- Challenge: Non-words have no spec; model fallback is best-effort, and a lexicon-miss gate could reject legitimate rare Spanish words.
- Holds up? Yes. Reproduced on :9101 (maison -> noun f 'house', fromage -> ipa fɾomaxe). Cached junk is shared and bonjour already 422s, so the not-found path is intended. Fix must be conservative (reject only when lexicon misses AND model gave no known respelling).
- Final verdict: validated

Fix: 6eb0d1e: Spanish lookup refuses a word the lexicon lacks (Lexis.require_known_word, app/content/enrich.py) plus an empty-entry rule in prompts/es/enrich.md. Limitation: a French word the Spanish lexicon happens to list (maison, freq 0.91) is only caught by the prompt rule; fromage/bonjour-type words are refused deterministically.

## Post-deploy check (2026-11-30, 08ef024 on the Spanish box)
Partially fixed. `fromage`, `bonjour`, `chien`, `pain` are refused, but `maison` (and
`house`) still return a gloss: the Spanish forms table has them (wordfreq sees them in
Spanish text, 0.91 and 15.85 per million), so `lexicon.known()` is true. A stricter rule
(Wiktionary gloss or >= 1 per million) would also refuse 107 real course words (atasco,
churro, ducharse, caloría…), so it was not adopted. Residual, low: a French word that is
also frequent in Spanish text can still be looked up. Lookups cached before the fix are
served from `vocab_lookups` without re-checking.

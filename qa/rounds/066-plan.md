# QA round 066 — plan

- date: 2026-11-29
- app under test: Spanish (DELE) instance of branch `feat/spanish-parallel` (HEAD b409bf6, draft PR #146), container
  `multilingual-es-app-1` on the box, `LANGUAGE=es`, own DB. Reach from the Mac at `http://127.0.0.1:9101`
  (ssh tunnel; single origin: SPA at `/`, API at root paths, e.g. `/auth/signup`, `/content/path?level=a1`).
  Use 9101 instead of the :9000/:5173 in the agent docs. Ollama borrowed read-only (qwen2.5:7b). STT + TTS enabled.
  Invite code: read from the scratchpad file given in each tester prompt; never write it into the repo/issues/plan.
- scope: first QA round on the Spanish language pack: French leakage, Spanish content correctness A1-B2,
  Spanish speaking loop, level/path/readiness, writing feedback and My deck.
- issue ids for this round start at 1193 (highest existing: 1192).
- safety: box is live; never touch the French app/DB/ollama; all test accounts `@qa.test`.

## Change surface (highest risk first)
1. Language pack (`app/lang/__init__.py`): UI strings, brand, prompt_dir "es", canned openers, Piper voice, locale.
2. New content `content-es/{a1,a2,b1,b2}` (es_ / es- ids), DELE-style mocks.
3. Speaking prompts in Spanish; STT/TTS language wiring.
4. Hardcoded French copy / TEF / CLB / Canada wording in the shared SPA and API (Exam, Readiness, Speaking, onboarding).
5. Answer normalization (accents, ¿ ¡, case) for typed Spanish answers.

## Hypotheses (ranked)

| # | area | hypothesis | how to probe | persona |
|---|------|------------|--------------|---------|
| H1 | leakage-ui | Shared SPA screens still show French copy/placeholders, "TEF", "CLB", "Canada", fr-CA, French words in buttons/empty states | walk every tab at every level; grep visible text; console | qa-browser-tester absolute-beginner |
| H2 | leakage-llm | Tutor drill, grammar_explain, writing_feedback, vocab_enrich, speech_translate answer in/about French or with French examples | curl each endpoint with Spanish input; read output language | qa-tester returning-learner |
| H3 | answers | Exercise checking rejects correct Spanish (missing accent, ñ, ¿¡, case, trailing punctuation, ü) or accepts wrong; keys wrong in lessons/reading/listening | pull lessons/exercises per level, submit the key, accentless key, wrong answer | qa-tester exam-crammer |
| H4 | content | Reading/listening sets have broken keys, missing/French audio, truncated items; speaking topics/writing tasks in French or wrong level | fetch all sets per level; fetch audio; check content-type/size | qa-tester exam-crammer |
| H5 | mocks | es-mock-* per level: wrong section counts, scoring, CLB/TEF wording in results, readiness derived wrongly | start/submit mocks a1-b2; read result payload | qa-tester exam-crammer + browser |
| H6 | speaking | Opener not Spanish, TTS voice not Spanish or fails, STT lang wrong, translate-turn wrong direction, persona slips (judge prompt bug), history/vocab-review broken | speaking endpoints with TTS audio upload; browser flow | qa-tester returning-learner + browser |
| H7 | levels/path | Level switching a1<->b2 loses/ghosts progress, path locks/waive wrong, readiness/group board French/crash | switch levels, waive, check path/readiness/board | qa-tester edge-case-breaker |
| H8 | vocab/srs | Deck browse/review/SRS shows French or wrong ids, es_ prefix gates, My deck lookup falls back to model badly (note only) | vocab endpoints; browser My deck | qa-browser-tester returning-learner |
| H9 | input | Unicode/long/empty/odd inputs (ñ, ¿, emoji, NFD accents, 10k chars, SQLi) cause 500s or French errors; id-prefix gate (fr ids on es app) | curl edge cases; cross-language ids | qa-tester edge-case-breaker |
| H10 | auth | signup/login/invite/errors localized or at least not French; qa.test accounts | curl | edge-case-breaker |

## Coverage gaps
- Entire Spanish pack has no QA history; only unit tests and check_content.py.
- No native-speaker review; speaking prompts untested with a live model.

## Charters / id blocks
- qa-tester returning-learner (ids 1193-1209): H2, H6, H8 (API side).
- qa-tester exam-crammer (ids 1210-1229): H3, H4, H5.
- qa-tester edge-case-breaker (ids 1230-1249): H7, H9, H10.
- qa-browser-tester absolute-beginner (ids 1250-1269): H1, H5 (UI), H6 (UI), H8 (My deck UI).

## Don't re-file (already settled)
- No Spanish lexicon (My deck falls back to the model) — note behavior only.
- DELE mocks have 1 writing task; B1 single-paper sets use `exam: tcf`; no C1/C2; no native review.
- 7B model quality / latency of 1-4 s; occasional persona slip only if a prompt change plausibly fixes it.
- Prior French-app rejected/deferred issues in qa/issues (e.g. 721, 730, 880, 881, 892).

<!-- Outcomes appended below after the round. -->

## Outcomes (post-round)
Filed 25 (1193-1196, 1210-1216, 1230-1235, 1250-1257). Gate: 14 validated and fixed (78f25f5), 6 rejected (1210, 1211, 1212, 1231, 1232, 1257 dup/by design), 1233 rejected by critic (title set at runtime), 4 deferred (1214, 1216, 1234, 1235), 0 needs-info.
Confirmed: H1 (1250-1252), H2/H6 (1193, 1194, 1195, 1196), H3 (1213), H5 (1252, 1254), H8 (1230, 1255), H9 (deferred 1234/1235). Refuted: H3 keys/H4 audio+keys sound, H10 auth, id-prefix gate sound.

# QA round 067 — plan

- date: 2026-11-30
- app under test: Spanish (DELE) instance of branch `feat/spanish-parallel` (deployed 991248b; local HEAD f99fdea adds only tests/bench/changelog; draft PR #146), container `multilingual-es-app-1`, `LANGUAGE=es`, own DB. Reach at `http://127.0.0.1:9101` (ssh tunnel; single origin: SPA at `/`, API at root paths). Use 9101 instead of :9000/:5173 in agent docs. Ollama borrowed read-only. STT + TTS enabled.
- invite code: read from the scratchpad file passed in each tester prompt; never written into repo/issues/plan.
- scope: regression since round 066 (change surface `00916ea..HEAD`) plus re-verify the 14 round-066 fixes (78f25f5).
- issue ids start at 1258 (highest existing: 1257).
- safety: box is live; never touch the French app (9000)/DB/compose/Ollama; HTTP via 9101 only; all accounts `@qa.test`; no docker/ssh from testers.

## Change surface (highest risk first)
1. Spanish lexicon for My deck lookup (app/content/{lexicon,lookup,forms,enrich,conjugation,personal_api}.py, es_*.tsv.gz, prompts/es/{enrich,forms}.md) — brand new, large data-driven code.
2. Personal card pos/gender + signup email validation (c5872e9) — new validators, edge-prone.
3. Speech opener level/topic validation (topics.py) and Section A examiner staying in role (88c7775).
4. DELE A1 mocks with 2 writing tasks (b5da3e6) — mock start/submit/scoring.
5. "Short-text" label replacing TCF (387e606) in SPA + B1 set titles.
6. Round 066 fixes (78f25f5) — regression.

## Hypotheses (ranked)

| # | area | hypothesis | how to probe | persona |
|---|------|------------|--------------|---------|
| H1 | lexicon | Lookup mishandles accentless/accented input, reflexives (levantarse), ñ, inflected forms; wrong gender/pos; multi-sense gloss garbled; conjugation tables wrong/irregular verbs | lookup many words incl. irregulars (ir, tener, pedir), accentless (cancion), NFD, uppercase | edge-case-breaker |
| H2 | lexicon-fallback | Words not in lexicon / French words / junk / very long input 500 or return French; model fallback leaks French; lexicon-hit still triggers LLM or vice versa | lookup missing words, French words (maison), emoji, 10k chars, SQLi | edge-case-breaker |
| H3 | validation | Personal card pos/gender and signup email validators reject valid (plus-addressing, unicode, uppercase, ñ in words) or accept junk; gender on non-nouns; error shape | curl edge values; regress 1230 key collision | edge-case-breaker |
| H4 | speech | Opener validation rejects valid levels/topics or still accepts junk (1234 fix); Section A examiner still coaches/breaks role/answers in English or French | speech endpoints with valid/invalid level+topic; Section A turns | edge-case-breaker |
| H5 | mock | A1 mocks with 2 writing tasks: submit with 1 task, empty task, extra task, scoring/readiness mis-sum, result shows one task only, other levels' mocks broken | start/submit es-mock a1 and a2-b2; read result | exam-crammer |
| H6 | regress-066 | 066 fixes regress: answer normalization, readiness after mock (1254), CLB/TEF wording (1252), writing feedback level claims (1253), slugs/titles, decks | re-run each 066 repro | exam-crammer |
| H7 | ui-lookup | My deck lookup UI: result layout, conjugation table overflow, gender badges, credits page/footer, Short-text label, French leakage on new screens | browser walk | absolute-beginner (browser) |
| H8 | ui-mock | A1 mock writing UI shows both tasks, counters, submit flow; Short-text label in Comprehension/Decks/Deck | browser walk | absolute-beginner (browser) |

## Coverage gaps
- Lexicon has no QA history. Speech Section A role-keeping depends on a 7B model (note only unless a prompt fix is plausible).

## Charters / id blocks
- qa-tester edge-case-breaker (ids 1258-1279): H1, H2, H3, H4.
- qa-tester exam-crammer (ids 1280-1299): H5, H6.
- qa-browser-tester absolute-beginner (ids 1300-1319): H7, H8.

## Don't re-file (already settled)
- 1214, 1216 deferred; 1234/1235 (now fixed per 066 follow-up, regress only); rejected 1210-1212, 1231-1233, 1257.
- 7B model quality/latency; no C1/C2; no native review; prior French-app rejected/deferred items.

<!-- Outcomes appended below after the round. -->

## Outcomes (post-round)
Filed 16 (1258-1262, 1280-1285, 1300-1305). Gate: 13 validated and fixed (done), 3 deferred (1261, 1284, 1305), 0 rejected, 0 needs-info. 1301 closed as dup of 1258.
Fix commits (feat/spanish-parallel, not pushed): 1258+1301 6eb0d1e; 1259+1262 48ce1a7; 1260 d67fa34; 1280 03d68be; 1302+1304 3fc0943; 1283+1285 3e464c4; 1282 b4c4746; 1303 1fbbb5f; 1281 7b22ae5; 1304 d86af0b; 1300 ee813ac; issue closure 542c87d.
Hypotheses: H1 partly confirmed (1260, 1261; lexicon itself sound). H2 confirmed (1258, 1262). H3 refuted for signup email; 1259 confirmed. H4 mostly refuted (opener fallback is wontfix 1234; Section A stays in role; spoken injection drop = 7B quality, not filed). H5 refuted for DELE mocks (1285 on level-practice mocks). H6 mostly held; 1193 not holding (1280), residuals 1282, 1283, 1284. H7 confirmed (1300, 1301, 1302). H8 confirmed (1303, 1304, 1305).
Not covered: phone-width overflow, multi-turn Section A with audio beyond one run, writing Task 2 submit in UI, accentless lookup in UI.

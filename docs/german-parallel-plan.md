# German parallel system: plan

Branch: `feat/german-parallel`, cut from `feat/spanish-parallel` (the pack machinery
lives there). Goal: a German study app on **the same skeleton** as French and
Spanish, later merged behind a language option. Same rule as Spanish
(`docs/spanish-parallel-plan.md`): **one codebase; the language is data, chosen by
`LANGUAGE`**. `LANGUAGE=fr` and `LANGUAGE=es` must behave exactly as before.

## Decisions

- **Standard German (Germany) only.** No Austrian/Swiss spellings or vocabulary.
- **Exams stay fluid.** No exam family (Goethe / telc / ÖSD / TestDaF) is chosen.
  The UI names none ("German exam", "level estimate", Band scale); mocks are level
  practice mocks with the default format. A diploma format can be added later as
  one more `PassRule` in `app/exam/clb.py`.
- Ids are prefixed `de_` / `de-`; the vocab word field is `de:`; `gender` may be
  `n` (neuter) — only packs whose `Lexis.genders` include it accept it.
- Decks are German-only (no shared ids, cards or audio with French/Spanish).

## Wave 0 (lead) — done in the first commit

Two-language assumptions generalised to N packs: `check_parity.py` gates every
non-French pack that has a level; the drift regex covers every pack code; parity
tests are parametrised; `Lexis.genders` + `LanguagePack.noun_genders` drive every
gender check (content, My deck, enrich, forms); the web shows `(n)`; the word-field
alias accepts every pack code; the `de` pack and `content-de/` are scaffolded.

## Waves

| wave | slice | owner | needs |
|---|---|---|---|
| 1 | **A backend**: German `Lexis` (articles by case, gender endings incl. neuter, persons, `sich`, weak-verb rule, separable verbs in conjugation), typed answers accept ae/oe/ue/ss for ä/ö/ü/ß, Piper voices + Whisper word-voice bench, Dockerfile, `docker-compose.de.yml` (port 9002), CI boots `de` | agent | 0 |
| 1 | **B lexicon**: `build_lexicon_de.py` (Wiktionary + wordfreq → gloss/forms/conj/gender), German IPA builder (Wiktionary IPA, espeak-ng fallback) | agent | 0 |
| 1 | **C prompts + A1 speaking/writing**: every `prompts/de/` sibling, A1 topics (both sections), A1 writing tasks — target_vocab id list sent to D first | agent | 0 |
| 1 | **D A1 bank**: vocab mirroring French A1 deck topics, lessons, path, audio, IPA | agent | 0, C's ids |
| 2 | A1 reading ∥ A1 listening (authored from the A1 theme files, coverage floor 100) | 2 agents | D |
| 2 | A1 level practice mocks | lead | C, D |
| 3 | Deploy on the box (`~/projects/multilingual-de`, port 9002, French Ollama, CPU Whisper) + qa-planner round | lead | 1–2 |
| 4+ | A2, B1, B2: bank ∥ speaking+writing, then reading ∥ listening, then mocks | agents | previous |
| later | native review, an exam family, C1/C2, merge behind a picker | — | tested German |

Each slice: build → `LANGUAGE=de scripts/check_content.py` + `check_parity.py` +
ruff + pytest (+ web build/tests when touched) → changelog → commit → merge into
`feat/german-parallel` → CI green.

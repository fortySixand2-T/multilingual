# Spanish parallel system: plan

Branch: `feat/spanish-parallel`. Goal: a Spanish (DELE/SIELE) study app built on
**the same skeleton** as the French TEF app, so the two can later be merged and
offered as a language option. Until then Spanish runs as its own deployment.

## The rule the plan hangs on

**One codebase. The language is data, chosen by a single setting.**

- `LANGUAGE=fr` (default) must behave **byte-for-byte like `main`**. The whole
  existing test suite is the regression gate for that, and it runs unchanged.
- `LANGUAGE=es` swaps in a *language pack*. No Spanish-only modules, no forked
  screens. If Spanish needs a code path, it goes behind a pack field.
- Content lives in a **parallel tree**: `content/` stays French and is never
  moved; Spanish is `content-es/` with the identical layout
  (`<level>/{path.yaml,lessons,vocab,comprehension,speaking,writing,exam,audio}`).

## What a language pack holds (`app/lang/`)

| field | French | Spanish |
|---|---|---|
| `code`, `name` | `fr`, French | `es`, Spanish |
| `content_root` | `content` | `content-es` |
| STT / TTS language | `fr` | `es` |
| macOS `say` voices (gen_audio) | Amélie (qc), Jacques (fr) | Mónica (es), Paulina (mx) |
| Piper voices | fr_FR-* | es_ES-* / es_MX-* |
| prompt dir (tutor, examiner, writing grader) | current files | `prompts/es/` siblings |
| articles stripped for headword matching | le, la, l', les, un, une… | el, la, los, las, un, una… |
| exam families | TEF / TCF / DELF | SIELE / DELE |
| lexicon tables (gloss, gender, conj, forms, IPA) | `fr_*.tsv.gz` | absent at first → features degrade cleanly |

Vocab YAML keeps its shape. The word field is spelled for the language
(`fr:` / `es:`); the model accepts either via an alias, so no consumer changes.

## Merge-readiness rules (cheap now, expensive later)

1. **Spanish ids are prefixed `es_`/`es-`** (vocab, lessons, exercises, units,
   comprehension, speaking, writing, exam). Content ids are DB primary keys and
   FSRS card keys; prefixing means a future shared DB cannot collide.
   `check_content.py` enforces it.
2. Spanish content passes **every existing invariant** (`check_content.py`
   run against `content-es/`).
3. No French string is edited to make Spanish work; it moves behind the pack.

## Similarity checks (`scripts/check_parity.py`, run in CI)

- **Structure**: every level dir Spanish has, has the same sub-dirs and file
  kinds as French; every French prompt has a Spanish sibling.
- **Schema**: every Spanish file loads with the same models and loaders.
- **Code drift**: no module imports from a Spanish-only path; pack is the only
  switch (`grep` for `== "es"` outside `app/lang/` fails the check).
- **Report**: per-level counts (vocab / lessons / sets / topics / tasks / mocks)
  French vs Spanish, printed as a parity table. Informational, not a gate.

## Slices

Each slice: build → `check_content` + `check_parity` + ruff + pytest (+ web build
and tests) → commit → push → CI green.

| # | slice | who | depends on |
|---|---|---|---|
| 0 | Plan, language pack, `LANGUAGE` setting, fr default, `check_parity.py`, `content-es/` scaffold | me | — |
| 1 | Backend plumbing: STT/TTS lang, prompts per pack, gen_audio voices, scripts take `--lang` | agent A (worktree) | 0 |
| 2 | Web: language from `/health` meta, labels and speech locale from it | agent B (worktree) | 0 |
| 3 | Spanish A1 bank: vocab + lessons + path, audio | agent C (worktree) | 0 |
| 4 | Spanish A1 speaking topics + writing tasks + tutor/examiner prompts (es) | agent D (worktree) | 0 |
| 5 | Spanish A1 comprehension (reading + listening), authored from the A1 vocab | agent | 3 |
| 6 | DELE A1 mock + scoring (DELE: /25 per section, pass 60%); SIELE cross-level later | agent | 3–5 |
| 7 | Spanish deploy: compose profile on the box (separate DB, port), QA round (`qa-planner`) | me | 1–6 |
| 8+ | A2, B1, B2 — one level per PR, same rhythm | agents | 7 |
| later | Lexicon tables for Spanish (Wiktionary glosses, gender, conjugation); merge as a user-chosen option (`lang` column on content tables, picker in the SPA) | — | tested Spanish |

Slices 1–4 run in parallel, each agent in its own worktree branched from the
slice-0 commit, each merging back into `feat/spanish-parallel` after green.

## Out of scope until Spanish is tested

Changing the French content, the French UI copy, or the DB schema.

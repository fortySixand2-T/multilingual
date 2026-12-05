# German content (`LANGUAGE=de`)

The German twin of `content/`, with the **identical layout**
(`<level>/{path.yaml,lessons,vocab,comprehension,speaking,writing,exam,audio}`)
and the same rules — see `.claude/skills/content-expansion/SKILL.md` and
`docs/german-parallel-plan.md`. Differences from French:

- Standard German (Germany) only; no Austrian or Swiss variants
- vocab cards spell the word field `de:` (`fr:` in French); nouns are written with
  their article and a capital (`der Hund`), and `gender` may be `n` (neuter)
- every id (vocab, lesson, exercise, unit, set, topic, task, mock) starts `de_` or `de-`
- decks are German-only: mirror the French deck *topics*, never reuse its data or ids
- no exam family yet: mocks are level practice mocks (`format` left at its default)
- validate with `LANGUAGE=de python scripts/check_content.py` and
  `python scripts/check_parity.py`; audio with `LANGUAGE=de python scripts/gen_audio.py <level>`

# Spanish content (`LANGUAGE=es`)

The Spanish twin of `content/`, with the **identical layout**
(`<level>/{path.yaml,lessons,vocab,comprehension,speaking,writing,exam,audio}`)
and the same rules — see `.claude/skills/content-expansion/SKILL.md` and
`docs/spanish-parallel-plan.md`. Differences from French:

- vocab cards spell the word field `es:` (`fr:` in French)
- every id (vocab, lesson, exercise, unit, set, topic, task, mock) starts `es_` or `es-`
- validate with `LANGUAGE=es python scripts/check_content.py` and
  `python scripts/check_parity.py`; audio with `LANGUAGE=es python scripts/gen_audio.py <level>`

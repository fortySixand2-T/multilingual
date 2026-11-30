"""Present-tense conjugation of the pack's common verbs, from Wiktionary
(`data/<code>_conj.tsv.gz`, built by scripts/build_conj_table.py and
scripts/build_lexicon_es.py), for the verb decks: each card shows its verb with every
subject pronoun. The grammar (persons, reflexives, elision) is the pack's `lexis`.

A card's word may be more than a bare infinitive: pronominal (se lever, s'asseoir,
levantarse) or a phrase (faire face à, se rendre compte, darse cuenta); its head verb
is conjugated and the rest kept. Wiktionary is CC BY-SA 4.0.
"""

from __future__ import annotations

import functools
import gzip
from pathlib import Path

from app.lang import current_pack


def _table() -> dict[str, tuple[str, ...]]:
    """{infinitive: six present forms}, "" for a person the verb has none for; empty
    for a language pack with no lexicon."""
    return _load(current_pack().lexicon_path("conj.tsv.gz"))


@functools.cache
def _load(path: Path | None) -> dict[str, tuple[str, ...]]:
    if not (path and path.exists()):
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return {w: tuple(rest) for w, *rest in (line.rstrip("\n").split("\t") for line in f)}


def _parse(word: str) -> tuple[bool, str, str]:
    """(pronominal, head infinitive, the rest): "se rendre compte" -> (True, "rendre",
    "compte"), "darse cuenta" -> (True, "dar", "cuenta")."""
    lexis = current_pack().lexis
    w = word.strip().lower()
    prefix = next((p for p in lexis.pronominal_prefixes if w.startswith(p)), "")
    head, _, rest = w[len(prefix) :].partition(" ")
    suffix = lexis.pronominal_suffix
    if suffix and head.endswith("r" + suffix):
        return True, head[: -len(suffix)], rest
    return bool(prefix), head, rest


def _elides(word: str, verb: str) -> bool:
    """True before a vowel or a mute h: j'achète, m'assieds, but je hais."""
    lexis = current_pack().lexis
    return word.startswith(tuple(lexis.elides_before)) and not (
        word.startswith("h") and verb in lexis.h_aspire
    )


def present(word: str) -> list[tuple[str, str]] | None:
    """[(subject, verb), …] for each person the verb has: ("je", "vais"), ("j'", "achète"),
    ("il / elle / on", "se lève"); None for a word with no table. Impersonal verbs
    (falloir, valoir mieux) have one form only."""
    lexis = current_pack().lexis
    pronominal, head, rest = _parse(word)
    forms = _table().get(head)
    if not forms:
        return None
    if word.strip().lower() in lexis.impersonal:
        return [(lexis.impersonal_subject, f"{forms[2]} {rest}".strip())]
    out = []
    for person, reflexive, form in zip(lexis.persons, lexis.reflexives, forms, strict=True):
        if not form:
            continue
        if pronominal:
            elided = reflexive in ("me", "te", "se") and _elides(form, head)
            form = f"{reflexive[0]}'{form}" if elided else f"{reflexive} {form}"
        elif person == lexis.persons[0] and _elides(form, head):
            person = person[0] + "'"
        out.append((person, f"{form} {rest}".strip()))
    return out


def group(word: str) -> str:
    """ "regular" or "irregular" by the pack's rule (French: the -er verbs bar aller and
    the -issons -ir verbs; Spanish: stem + regular endings), "" for a word with no table."""
    _, head, _ = _parse(word)
    forms = _table().get(head)
    if not forms:
        return ""
    return "regular" if current_pack().lexis.regular(head, forms) else "irregular"

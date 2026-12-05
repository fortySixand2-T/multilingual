"""Present-tense conjugation of the pack's common verbs, from Wiktionary
(`data/<code>_conj.tsv.gz`, built by scripts/build_conj_table.py and
scripts/build_lexicon_es.py), for the verb decks: each card shows its verb with every
subject pronoun. The grammar (persons, reflexives, elision, word order, separable
particles) is the pack's `lexis`.

A card's word may be more than a bare infinitive: pronominal (se lever, s'asseoir,
levantarse, sich freuen), separable (aufstehen) or a phrase (faire face à, se rendre
compte, darse cuenta, Angst haben); its head verb is conjugated and the rest kept.
Wiktionary is CC BY-SA 4.0.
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
    "compte"), "darse cuenta" -> (True, "dar", "cuenta"); a verb-second phrase ends in
    its head: "Angst haben" -> (False, "haben", "Angst"). The rest keeps its case."""
    lexis = current_pack().lexis
    w = word.strip()
    prefix = next((p for p in lexis.pronominal_prefixes if w.lower().startswith(p)), "")
    w = w[len(prefix) :]
    if lexis.verb_second:
        rest, _, head = w.rpartition(" ")
    else:
        head, _, rest = w.partition(" ")
    head = head.lower()
    suffix = lexis.pronominal_suffix
    if suffix and head.endswith("r" + suffix):
        return True, head[: -len(suffix)], rest
    return bool(prefix), head, rest


def infinitives() -> list[str]:
    """Every verb the pack's conjugation table has."""
    return list(_table())


def separable(verb: str) -> tuple[str, str, tuple[str, ...] | None]:
    """(base verb, separable particle, the base's present forms): "aufstehen" ->
    ("stehen", "auf", ("stehe", …)), from the base verb's table, or from the whole
    verb's when each of its forms already ends in the particle ("stehe auf"). A verb
    no particle splits off (antworten, every French and Spanish verb) is
    (verb, "", its forms)."""
    table = _table()
    forms = table.get(verb)
    for p in current_pack().lexis.separable_prefixes:
        base = verb.removeprefix(p)
        if base == verb or not base:
            continue
        if base in table:
            return base, p, table[base]
        if forms and all(f.endswith(" " + p) for f in forms if f):
            return base, p, tuple(f.removesuffix(" " + p) for f in forms)
    return verb, "", forms


def _elides(word: str, verb: str) -> bool:
    """True before a vowel or a mute h: j'achète, m'assieds, but je hais."""
    lexis = current_pack().lexis
    return word.startswith(tuple(lexis.elides_before)) and not (
        word.startswith("h") and verb in lexis.h_aspire
    )


def _clause(*parts: str) -> str:
    return " ".join(p for p in parts if p)


def present(word: str) -> list[tuple[str, str]] | None:
    """[(subject, verb), …] for each person the verb has: ("je", "vais"), ("j'", "achète"),
    ("il / elle / on", "se lève"), ("ich", "stehe auf"), ("ich", "freue mich"); None for
    a word with no table. Impersonal verbs (falloir, valoir mieux) have one form only."""
    lexis = current_pack().lexis
    pronominal, head, rest = _parse(word)
    head, particle, forms = separable(head)
    if not forms:
        return None
    if word.strip().lower() in lexis.impersonal:
        return [(lexis.impersonal_subject, _clause(forms[2], rest, particle))]
    out = []
    for person, reflexive, form in zip(lexis.persons, lexis.reflexives, forms, strict=True):
        if not form:
            continue
        if pronominal and lexis.verb_second:
            form = f"{form} {reflexive}"
        elif pronominal:
            elided = reflexive in ("me", "te", "se") and _elides(form, head)
            form = f"{reflexive[0]}'{form}" if elided else f"{reflexive} {form}"
        elif person == lexis.persons[0] and _elides(form, head):
            person = person[0] + "'"
        out.append((person, _clause(form, rest, particle)))
    return out


def group(word: str) -> str:
    """ "regular" or "irregular" by the pack's rule (French: the -er verbs bar aller and
    the -issons -ir verbs; Spanish: stem + regular endings; German: weak verbs, a
    separable one judged by its base verb), "" for a word with no table."""
    head, _, forms = separable(_parse(word)[1])
    if not forms:
        return ""
    return "regular" if current_pack().lexis.regular(head, forms) else "irregular"


def surface_forms(verb: str) -> tuple[set[str], set[str], str]:
    """How a verb shows up in running text besides its infinitive, for the content
    coverage check: (forms that stand alone, forms that need the particle later in
    the clause, the separable particle). German anschließen -> ({"anschließt", …,
    "anzuschließen"}, {"schließe", "schließt", …}, "an"): "dass er es anschließt" and
    "anzuschließen" count, and a bare "schließt" counts only with
    its "an". Participles are the regular patterns (gekauft, geschlagen, verkauft,
    studiert); a vowel change (verschwunden) is not modelled.
    Empty for a word the verb table lacks."""
    lexis = current_pack().lexis
    base, particle, forms = separable(verb)
    if not forms:
        return set(), set(), ""
    present = {f.split()[0] for f in forms if f}
    stem = base[:-2] if base.endswith("en") else base[:-1]
    if not lexis.participle_prefix:
        participles = set()
    elif base.startswith(lexis.inseparable_prefixes) or base.endswith("ieren"):
        participles = {stem + "t", stem + "et", base}
    else:
        ge = lexis.participle_prefix
        participles = {ge + stem + "t", ge + stem + "et", ge + base}
    standalone = {particle + f for f in present | participles}
    if particle:
        standalone.add(particle + "zu" + base)
        return standalone, present, particle
    return standalone, set(), ""

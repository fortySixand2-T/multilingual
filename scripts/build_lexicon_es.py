"""Build the Spanish lexicon in app/content/data from kaikki.org's English Wiktionary
extract of Spanish. These are the same four tables, in the same formats, that French
builds from Lexique and Wiktionary:

  es_forms.tsv.gz   <form>\t<pos>\t<frequency>\t<note>\t<singular>  (scripts/build_forms_table.py)
  es_gender.tsv     <noun>\t<m|f|mf>                              (scripts/build_gender_table.py)
  es_gloss.tsv.gz   <word>\t<pos>\t<gender>\t<gloss>              (scripts/build_gloss_table.py)
  es_conj.tsv.gz    <infinitive>\t<yo>\t<tú>\t<él>\t<nosotros>\t<vosotros>\t<ellos>
                                                                  (scripts/build_conj_table.py)

Spanish has no Lexique, so frequency is wordfreq's (Zipf z -> 10**(z-3) per million).
Part of speech, gender, the plural -> singular link and the adjective form note all come
from the Wiktionary entries.

  - A form's usual part of speech is the one whose readings carry at least two thirds of
    the frequency. Each reading is weighted by its own word: casa the noun by casa, and
    casa the verb form by casar.
  - Its note comes from its adjective form-of senses ("feminine plural of bueno" -> "f. pl.").
  - Its singular comes from a "plural of" noun sense (casas -> casa).

Wiktionary is CC BY-SA 4.0. The wordfreq data is CC BY-SA 4.0 too. See
app/content/data/NOTICE.md.

    pip install wordfreq  # build-time only
    curl -O https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl.gz
    python -m scripts.build_lexicon_es kaikki.org-dictionary-Spanish.jsonl.gz
"""

from __future__ import annotations

import functools
import gzip
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from wordfreq import zipf_frequency

from app.content.loader import load_level_vocab
from app.lang import PACKS
from scripts import build_gloss_table as gl
from scripts.build_conj_table import conjugation

DATA = gl.DATA
MIN_FREQ = 1.0  # per million words, as for French
_WORD = re.compile(r"^[a-záéíóúüñ]+$")
# Senses a learner of standard Spanish doesn't need: French's list without its regions,
# plus Spanish's own labels.
SKIP_TAGS = (gl.SKIP_TAGS - set(gl.SKIP_TAGS_REGIONAL)) | {
    "Internet",
    "with-voseo",
    "proscribed",
    "nonstandard",
    "pronunciation-spelling",
    "uncommon",
    "eye-dialect",
    "dialectal",
}
# A sense used in only one or two places is regional (perro "clothes peg" is Chilean).
# A sense labelled with more places is everyday Spanish across them (computadora "computer").
REGIONS = set(
    "Mexico Chile El-Salvador Rioplatense Colombia Peru Bolivia Argentina Venezuela Nicaragua "
    "Honduras Dominican-Republic Costa-Rica Guatemala Cuba Ecuador Puerto-Rico Philippines "
    "Paraguay Canary-Islands Panama Central-America South-America US Uruguay Andalusia "
    "Caribbean Louisiana Asturias Equatorial-Guinea Galicia Aragon Murcia Extremadura".split()
)  # not Spain or Latin-America: each is half the Spanish-speaking world
INFINITIVES = ("ar", "er", "ir", "ír")
# Rows the rules can't reach (a learner's sense under a rarer or long one). Keep this
# to a handful of very common words, hand-checked.
OVERRIDES = {
    ("perro", "noun"): ("m", "dog"),  # its "dog (…)" sense is an encyclopedia line
    ("poder", "verb"): ("", "to be able to, can"),
    ("gustar", "verb"): ("", "to like, to please"),
    ("beber", "verb"): ("", "to drink"),  # not "to drink alcohol"
    ("fin", "noun"): ("m", "end, purpose"),  # every sense carries la fin's "archaic"
    ("calor", "noun"): ("m", "heat, warmth"),  # every sense carries la calor's "colloquial"
    ("coche", "noun"): ("m", "car, carriage"),  # "carriage" first
    ("tienda", "noun"): ("f", "shop, store, tent"),  # "tent" first
    ("caro", "adjective"): ("", "expensive, dear"),
    ("gato", "noun"): ("m", "cat"),  # not "cat (unspecified gender)"
    ("policía", "noun"): ("f", "police, police officer"),  # "civility, polity" first
    ("persona", "noun"): ("f", "person"),
    ("estado", "noun"): ("m", "state, condition"),
    ("cuenta", "noun"): ("f", "bill, account, count"),
    ("realidad", "noun"): ("f", "reality"),  # not "commodity"
    ("español", "noun"): ("m", "Spanish (language), Spaniard"),
    ("mundial", "adjective"): ("", "world, worldwide"),
    ("haber", "verb"): ("", "to have (auxiliary), there to be"),
    ("dejar", "verb"): ("", "to leave, to let, to allow"),
    ("quedar", "verb"): ("", "to remain, to stay, to be left"),
    ("querer", "verb"): ("", "to want, to love"),
    ("porque", "conjunction"): ("", "because"),
    ("nos", "pronoun"): ("", "us, ourselves"),  # not "we (masculine plural)"
    ("nosotros", "pronoun"): ("m", "we, us"),
    ("le", "pronoun"): ("", "to him, to her, to you (formal)"),
    ("sus", "adjective"): ("", "his, her, their, your (formal)"),
    # everyday words whose first sense carries a definition's bracket or misses one
    ("árbol", "noun"): ("m", "tree"),
    ("bueno", "adjective"): ("", "good"),
    ("malo", "adjective"): ("", "bad"),
    ("nuevo", "adjective"): ("", "new"),
    ("feliz", "adjective"): ("mf", "happy"),
    ("hombre", "noun"): ("m", "man, mankind"),
    ("niña", "noun"): ("f", "girl"),
    ("hijo", "noun"): ("m", "son, child"),
    ("mundo", "noun"): ("m", "world"),
    ("noche", "noun"): ("f", "night, evening"),
    ("semana", "noun"): ("f", "week"),
    ("mano", "noun"): ("f", "hand"),
    ("cabeza", "noun"): ("f", "head"),
    ("llave", "noun"): ("f", "key"),
    ("gafas", "noun"): ("f", "glasses"),
    ("muñeca", "noun"): ("f", "doll, wrist"),  # "doll" is filed under muñeco's feminine
    ("vacaciones", "noun"): ("f", "holidays, vacation"),  # a plural with its own entry
    # apocopic forms ("short for mucho"), which Wiktionary files as alternative forms
    ("muy", "adverb"): ("", "very"),
    ("mi", "adjective"): ("", "my"),
    ("tu", "adjective"): ("", "your (informal)"),
    ("su", "adjective"): ("", "his, her, their, your (formal)"),
}
ADJECTIVE_FIRST = {"mi", "mundial"}  # not the note mi, the World Cup
# Nouns Wiktionary gives both genders where a learner needs the usual one (el mar,
# el arte in the singular), and ones whose every sense carries a label.
GENDER_OVERRIDES = {"mar": "m", "arte": "m", "fin": "m", "calor": "m"}
CONJ_SKIP = frozenset({"multiword-construction", "vos-form", "obsolete", "uncommon", "negative"})
_REFLEXIVE = re.compile(r"^(?:me |te |se |nos |os )")
_FEMALE = re.compile(r"^female equivalent of [^,]+, (.+)$")


def skip(tags: set[str]) -> bool:
    """A sense's tags say it isn't standard Spanish."""
    return bool(tags & SKIP_TAGS) or 0 < len(tags & REGIONS) < 3


@functools.cache
def freq(word: str) -> float:
    """wordfreq's frequency per million words, 0 for a word it hasn't seen."""
    zipf = zipf_frequency(word, "es")
    return round(10 ** (zipf - 3), 2) if zipf else 0.0


def _entries(src: Path):
    with gzip.open(src, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("lang_code") == "es" and _WORD.match(d.get("word", "")):
                yield d


def _usable(senses: list[dict]) -> bool:
    """An entry with a sense worth knowing: a form-of sense counts, a slang one doesn't."""
    return any(not skip(set(s.get("tags", [])) - {"form-of"}) for s in senses)


def _genders(d: dict) -> set[str]:
    """m / f from a noun entry's head: "mfbysense" for estudiante, "f-p" for a form. A
    gender with a label doesn't count (fin is "m,f<l:archaic>", so masculine)."""
    out = set()
    for h in d.get("head_templates", []):
        args = h.get("args", {})
        heads = args.get("1", "") if h.get("name") == "es-noun" else ""
        for g in [*heads.split(","), args.get("g", "")]:
            if "<" in g:
                continue
            if g.startswith("mf"):
                out |= {"m", "f"}
            elif g[:1] in ("m", "f"):
                out.add(g[0])
    if not out:
        tags = {t for s in d.get("senses", []) for t in s.get("tags", [])}
        out = {g[0] for g in ("masculine", "feminine") if g in tags}
    return out


def _female_equivalent(sense: dict) -> str | None:
    """A form-of sense that still says what the word means: amiga's "female equivalent
    of amigo, friend" -> "friend"."""
    m = _FEMALE.match(sense["glosses"][0])
    return m.group(1) if m else None


def forms_and_gender(src: Path) -> tuple[list[str], dict[str, str]]:
    """es_forms lines, and the gender of each noun spelling."""
    score: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    adj_tags: dict[str, list[set[str]]] = defaultdict(list)  # form -> its adjective form-of tags
    lemmas: dict[str, set[str]] = defaultdict(set)  # form -> pos it is a lemma of
    plural_of: dict[str, str] = {}
    genders: dict[str, set[str]] = defaultdict(set)
    for d in _entries(src):
        word, senses = d["word"], d.get("senses", [])
        if not freq(word):
            continue
        pos = gl.POS.get(d.get("pos", ""), "")  # "" for an article, numeral …
        form_of = [s for s in senses if s.get("form_of")]
        lemma = form_of[0]["form_of"][0]["word"] if form_of and len(form_of) == len(senses) else ""
        score[word][pos] = max(score[word][pos], freq(lemma) if lemma else freq(word))
        if not lemma:
            lemmas[word].add(pos)
        elif pos == "adjective":
            adj_tags[word] += [set(s.get("tags", [])) for s in form_of]
        elif pos == "noun" and any("plural" in s.get("tags", []) for s in form_of):
            plural_of.setdefault(word, lemma)
        # The first noun entry's genders, then a later entry's only when it has one: la
        # capital and el capital differ in meaning, but la guitarra stays f although a
        # later entry is the guitarist, el or la guitarra.
        if pos == "noun" and _usable(senses) and (g := _genders(d)):
            if word not in genders or len(g) == 1:
                genders[word] |= g
    lines = []
    for word, by_pos in sorted(score.items()):
        total = sum(by_pos.values())
        top = max(by_pos, key=by_pos.get)
        dominant = top if by_pos[top] >= total * 2 / 3 else ""
        rows = [] if "adjective" in lemmas[word] else adj_tags.get(word, [])
        fem = bool(rows) and all("feminine" in t for t in rows)
        plural = bool(rows) and all("plural" in t for t in rows)
        note = " ".join(["f."] * fem + ["pl."] * plural)
        # a plural noun, unless it is a word of its own (gafas is a noun, las an article:
        # no plural of la the note)
        plural = top == "noun" and not lemmas[word] & {"noun", "pronoun", ""}
        singular = plural_of.get(word, "") if plural else ""
        lines.append(f"{word}\t{dominant}\t{freq(word):g}\t{note}\t{singular}\n")
    gender = {w: "mf" if g == {"m", "f"} else next(iter(g)) for w, g in genders.items() if g}
    return lines, gender | GENDER_OVERRIDES


def course_verbs() -> set[str]:
    """The infinitives the Spanish course's verb cards conjugate (darse cuenta -> dar)."""
    pack = PACKS["es"]
    cards = (
        v.fr
        for lv in pack.levels
        for v in load_level_vocab(pack.content_root, lv).values()
        if v.pos == "verb"
    )
    heads = (fr.split(" ")[0] for fr in cards)
    return {h[:-2] if h.endswith("rse") else h for h in heads}


def conj(src: Path) -> dict[str, list[str]]:
    """{infinitive: its six present forms} for every verb seen at least MIN_FREQ per
    million words, all its forms counted together, as Lexique counts a lemma, and every
    verb the course conjugates however rare (sazonar)."""
    keep = course_verbs()
    rows: dict[str, list[str]] = {}
    for d in _entries(src):
        word = d["word"]
        if d.get("pos") != "verb" or word in rows or not word.endswith(INFINITIVES):
            continue
        forms = {f["form"] for f in d.get("forms", []) if _WORD.match(f["form"])}
        if sum(map(freq, forms | {word})) < MIN_FREQ and word not in keep:
            continue
        present = conjugation(d, lambda _, form: freq(form), reflexive=_REFLEXIVE, skip=CONJ_SKIP)
        if present is not None:
            rows[word] = present
    return rows


def main(src: Path) -> None:
    forms, gender = forms_and_gender(src)
    with gzip.open(DATA / "es_forms.tsv.gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.writelines(forms)
    print(f"{len(forms)} forms", file=sys.stderr)

    header = (
        "# Spanish noun gender table, the source enrich.resolve_gender trusts.\n"
        "# Format: <word><TAB><m|f|mf>. Word is lowercase, accents kept, no article.\n"
        "# Generated from Wiktionary (kaikki.org) noun heads by scripts/build_lexicon_es.py;\n"
        "# a noun of both genders (estudiante, capital) is 'mf'. Wiktionary is CC BY-SA 4.0.\n"
    )
    lines = [f"{w}\t{g}\n" for w, g in sorted(gender.items())]
    (DATA / "es_gender.tsv").write_text(header + "".join(lines), encoding="utf-8")
    print(f"{len(lines)} genders", file=sys.stderr)

    common = gl.common_words(DATA / "es_forms.tsv.gz", MIN_FREQ)
    collect = functools.partial(gl.collect, src, "es", common, infinitives=INFINITIVES)
    found = collect(skip=skip, form_of=_female_equivalent)
    # A pronominal verb is a form-of entry (levantarse); its meaning is the verb's first
    # reflexive sense (levantar, reflexive: "to get up"), never a later one (acostarse is
    # "to go to bed" before it is "to sleep with").
    reflexive = collect(skip=lambda tags: "reflexive" not in tags or skip(tags - {"reflexive"}))
    for (word, pos), entries in reflexive.items():
        first = [(g, {0: senses[0]}) for g, senses in entries if senses.get(0)]
        if pos == "verb" and f"{word}se" in common and first:
            found.setdefault((f"{word}se", pos), first)
    rows = conj(src)
    verbs_first = {(word, "verb"): 1.0 for word in rows}  # el poder, el deber come second
    gl.write(
        found,
        DATA / "es_gloss.tsv.gz",
        overrides=OVERRIDES,
        adjective_first=ADJECTIVE_FIRST,
        freq=verbs_first,
    )

    with gzip.open(DATA / "es_conj.tsv.gz", "wt", encoding="utf-8", compresslevel=9) as out:
        for word, present in sorted(rows.items()):
            out.write("\t".join((word, *present)) + "\n")
    print(f"{len(rows)} verbs", file=sys.stderr)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

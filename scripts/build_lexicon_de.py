"""Build the German lexicon in app/content/data from kaikki.org's English Wiktionary
extract of German: the same four tables, in the same formats, as Spanish
(scripts/build_lexicon_es.py), plus the IPA scripts/build_vocab_ipa_de.py reads:

  de_forms.tsv.gz   <form>\t<pos>\t<frequency>\t<note>\t<singular>
  de_gender.tsv     <noun>\t<m|f|n>
  de_gloss.tsv.gz   <word>\t<pos>\t<gender>\t<gloss>
  de_conj.tsv.gz    <infinitive>\t<ich>\t<du>\t<er>\t<wir>\t<ihr>\t<sie>
  de_ipa.tsv.gz     <spelling>\t<broad IPA>

German specifics:
  - Keys are lowercase (hund, mädchen, essen), as the app looks words up lowercased: a
    noun and a verb spelled alike (Essen, essen) are one key with two parts of speech.
    Only de_ipa keeps the case, since Weg /veːk/ and weg /vɛk/ differ.
  - Three genders: m, f, n, from the noun's head template (Mädchen n). A noun with
    more is given its first standard one (Teil m, Joghurt m in Germany); a gender
    labelled Austrian, Swiss, rare or dated doesn't count.
  - A separable verb's present forms are its main-clause forms, written in full
    ("stehe auf", "stehst auf"); its subordinate-clause forms (aufstehe) are skipped.
  - A verb with a reflexive sense also gets a gloss row "sich <verb>" from its first
    reflexive sense (sich freuen: "to be glad"), as Spanish has levantarse.
  - The adjective form note stays empty: a German adjective form (großen) is many
    case/gender/number cells at once, not one "f. pl.".

Frequency is wordfreq's (Zipf z -> 10**(z-3) per million), as for Spanish. Wiktionary
and wordfreq are CC BY-SA 4.0; see app/content/data/NOTICE.md.

    pip install wordfreq  # build-time only
    curl -O https://kaikki.org/dictionary/German/kaikki.org-dictionary-German.jsonl.gz
    python -I scripts/build_lexicon_de.py kaikki.org-dictionary-German.jsonl.gz
"""

from __future__ import annotations

import functools
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from wordfreq import zipf_frequency

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a plain script

from app.content.loader import load_level_vocab
from app.lang import PACKS
from scripts import build_gloss_table as gl
from scripts.build_conj_table import conjugation
from scripts.build_vocab_ipa_de import broad

DATA = gl.DATA
MIN_FREQ = 1.0  # per million words: the gloss table's words, as for French and Spanish
# German writes far more distinct (compound) words than Spanish; this keeps the forms,
# gender and IPA tables near the Spanish ones' size while covering every course word.
MIN_FORM_FREQ = 0.05
_WORD = re.compile(r"^[a-zäöüßA-ZÄÖÜ][a-zäöüß]*$")
REGIONS = set(
    "Austria Switzerland Southern-Germany Northern-Germany Bavaria Swabia Berlin Saxony "
    "Westphalia Rhineland Liechtenstein South-Tyrol Luxembourg Palatinate Franconia "
    "Hesse Cologne Ruhr Low-German East-Germany GDR Alemannic Bavarian Austrian Swiss".split()
)
STANDARD = {"Germany", "standard"}  # a sense or IPA said of Germany is Standard German
SKIP_TAGS = (gl.SKIP_TAGS - set(gl.SKIP_TAGS_REGIONAL)) | {
    "Internet",
    "proscribed",
    "nonstandard",
    "uncommon",
    "eye-dialect",
    "dialectal",
    "regional",
    "poetic",
}
INFINITIVES = ("n",)  # gehen, wandern, lächeln, sein, tun
_NON_STANDARD_LABEL = re.compile(
    r"Austria|Swiss|Switzerland|South|rare|dated|obsolete|archaic|uncommon|regional|dialect"
    r"|nonstandard|colloquial",
    re.I,
)
# Rows the rules can't reach. Keep this to a handful of very common words, hand-checked.
OVERRIDES = {
    # the commonest words, whose meaning is a form-of sense or sits under a rarer one
    ("ich", "pronoun"): ("", "I"),
    ("es", "pronoun"): ("", "it"),
    ("sich", "pronoun"): ("", "oneself, himself, herself, itself, themselves"),
    ("mich", "pronoun"): ("", "me"),
    ("mir", "pronoun"): ("", "(to) me"),
    ("dich", "pronoun"): ("", "you (informal)"),
    ("dir", "pronoun"): ("", "(to) you (informal)"),
    ("ihn", "pronoun"): ("", "him, it"),
    ("ihm", "pronoun"): ("", "(to) him, (to) it"),
    ("uns", "pronoun"): ("", "us, (to) us"),
    ("euch", "pronoun"): ("", "you (plural), (to) you"),
    ("ihnen", "pronoun"): ("", "(to) them, (to) you (formal)"),
    ("ein", "adjective"): ("", "a, an, one"),
    ("in", "preposition"): ("", "in, into"),
    ("auf", "preposition"): ("", "on, onto, at"),
    ("für", "preposition"): ("", "for"),
    ("über", "preposition"): ("", "over, above, about"),
    ("ab", "preposition"): ("", "from, off"),
    ("ob", "conjunction"): ("", "whether, if"),
    # a preposition fused with the article
    ("im", "preposition"): ("", "in the"),
    ("ins", "preposition"): ("", "into the"),
    ("am", "preposition"): ("", "at the, on the"),
    ("zum", "preposition"): ("", "to the"),
    ("zur", "preposition"): ("", "to the"),
    ("vom", "preposition"): ("", "from the, of the"),
    ("beim", "preposition"): ("", "at the, near the"),
    ("ja", "adverb"): ("", "yes"),
    ("nein", "adverb"): ("", "no"),
    ("danke", "adverb"): ("", "thank you, thanks"),
    ("gerne", "adverb"): ("", "gladly, with pleasure"),
    ("werden", "verb"): ("", "to become, will"),
    ("sollen", "verb"): ("", "should, to be supposed to"),
    ("heißen", "verb"): ("", "to be called, to mean"),
    ("fahren", "verb"): ("", "to drive, to ride, to go"),
    ("sich freuen", "verb"): ("", "to be glad, to look forward to"),
    # everyday nouns whose first sense is a definition, a rarer sense or a bracket
    ("zug", "noun"): ("m", "train, move, draught"),
    ("katze", "noun"): ("f", "cat"),
    ("arbeit", "noun"): ("f", "work, job"),
    ("zeit", "noun"): ("f", "time"),
    ("tisch", "noun"): ("m", "table, desk"),
    ("frau", "noun"): ("f", "woman, wife, Mrs"),
    ("mann", "noun"): ("m", "man, husband"),
    ("haus", "noun"): ("n", "house, home, building"),
    ("kind", "noun"): ("n", "child, kid"),
    ("wasser", "noun"): ("n", "water"),
    ("buch", "noun"): ("n", "book"),
    ("tag", "noun"): ("m", "day"),
    ("bahnhof", "noun"): ("m", "train station, railway station"),
    ("joghurt", "noun"): ("m", "yogurt"),  # its one sense carries the rare die Joghurt's label
}
GENDER_OVERRIDES: dict[str, str] = {}
CONJ_SKIP = frozenset(
    {"multiword-construction", "subordinate-clause", "obsolete", "archaic", "dated", "rare"}
    | {"nonstandard", "uncommon", "colloquial", "dialectal", "regional"}
)
_NO_REFLEXIVE = re.compile(r"(?!)")  # German tables print no reflexive pronoun


def skip(tags: set[str]) -> bool:
    """A sense's tags say it isn't standard German (Austrian, Swiss, regional, slang …).
    A sense both reflexive and transitive is the plain verb's (waschen "to wash"); only
    a reflexive-only one belongs to sich waschen."""
    if tags & {"transitive", "intransitive", "ditransitive"}:
        tags = tags - {"reflexive"}
    return bool(tags & SKIP_TAGS) or bool(tags & REGIONS and "Germany" not in tags)


@functools.cache
def freq(word: str) -> float:
    """wordfreq's frequency per million words (case-folded), 0 for a word it hasn't seen."""
    zipf = zipf_frequency(word, "de")
    return round(10 ** (zipf - 3), 2) if zipf else 0.0


def _entries(src: Path):
    with gzip.open(src, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            word = d.get("word", "")
            if d.get("lang_code") == "de" and d.get("pos") != "name" and _WORD.match(word):
                yield d


def _usable(senses: list[dict]) -> bool:
    """An entry with a sense worth knowing: a form-of sense counts, a slang one doesn't."""
    return any(not skip(set(s.get("tags", [])) - {"form-of"}) for s in senses)


def _top_level(text: str, sep: str) -> list[str]:
    """`text` split on `sep` outside brackets: "m[Germany]:n[Austria, Swiss],s" -> ..."""
    parts, depth, cur = [], 0, ""
    for c in text:
        depth += (c in "[<(") - (c in "]>)")
        if c == sep and depth <= 0:
            parts.append(cur)
            cur = ""
        else:
            cur += c
    return [*parts, cur]


def _gender(d: dict) -> str:
    """m / f / n from a noun entry's de-noun head ("m,es:s,e" -> m; "m[Germany]:n[Austria]"
    -> m; "((<m.weak>,<f>))" -> m), else from its senses' tags; "" for a plural-only or
    adjectival noun."""
    for h in d.get("head_templates", []):
        if h.get("name") != "de-noun":
            continue
        spec = _top_level(h.get("args", {}).get("1", ""), ",")[0]
        found = []
        for token in _top_level(spec.lstrip("(<"), ":"):
            g = token.lstrip("(<")[:1]
            label = token[token.find("[") :] if "[" in token else ""
            if g in "mfn" and g:
                found.append((g, bool(_NON_STANDARD_LABEL.search(label))))
        standard = [g for g, labelled in found if not labelled]
        if standard or found:
            return (standard or [found[0][0]])[0]
    tags = Counter(
        t
        for s in d.get("senses", [])
        if not skip(set(s.get("tags", [])))
        for t in s.get("tags", [])
        if t in ("masculine", "feminine", "neuter")
    )
    return tags.most_common(1)[0][0][0] if len(tags) == 1 else ""


def ipa_of(d: dict) -> str:
    """The entry's Standard German IPA, broad. Preferred in this order: a stressed form
    (die diː, not dɪ), one said of Germany or "standard", a phonemic /…/ one. Never an
    Austrian, Swiss, southern or colloquial one."""
    best: tuple[int, str] | None = None
    for s in d.get("sounds", []):
        raw = s.get("ipa", "")
        tags = set(s.get("tags", []))
        if not raw or (tags & REGIONS and "Germany" not in tags):
            continue
        if _NON_STANDARD_LABEL.search(s.get("note", "")) and "Germany" not in s.get("note", ""):
            continue
        if "colloquial" in tags:
            continue
        rank = ("unstressed" in tags) * 4 + (not tags & STANDARD) * 2 + (not raw.startswith("/"))
        if best is None or rank < best[0]:
            best = (rank, raw)
    return broad(best[1]) if best else ""


def forms_gender_ipa(src: Path) -> tuple[list[str], dict[str, str], dict[str, str], set[str]]:
    """de_forms lines, each noun's gender, {spelling: IPA}, and every spelling seen."""
    score: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    lemmas: dict[str, set[str]] = defaultdict(set)  # form -> pos it is a lemma of
    plural_of: dict[str, str] = {}
    genders: dict[str, str] = {}
    ipas: dict[str, str] = {}
    spellings: set[str] = set()
    for d in _entries(src):
        word, senses = d["word"], d.get("senses", [])
        key = word.lower()
        if freq(word) < MIN_FORM_FREQ:
            continue
        spellings.add(word)
        if word not in ipas and (ipa := ipa_of(d)):
            ipas[word] = ipa
        pos = gl.POS.get(d.get("pos", ""), "")  # "" for an article, numeral …
        form_of = [s for s in senses if s.get("form_of")]
        lemma = form_of[0]["form_of"][0]["word"] if form_of and len(form_of) == len(senses) else ""
        score[key][pos] = max(score[key][pos], freq(lemma) if lemma else freq(word))
        if not lemma:
            lemmas[key].add(pos)
        elif pos == "noun" and any("plural" in s.get("tags", []) for s in form_of):
            plural_of.setdefault(key, lemma.lower())
        # The first usable noun entry's gender: der See (lake) before die See (sea).
        if pos == "noun" and not lemma and key not in genders and _usable(senses):
            if g := _gender(d):
                genders[key] = g
    lines = []
    for word, by_pos in sorted(score.items()):
        total = sum(by_pos.values())
        top = max(by_pos, key=by_pos.get)
        dominant = top if by_pos[top] >= total * 2 / 3 else ""
        plural = top == "noun" and not lemmas[word] & {"noun", "pronoun", ""}
        singular = plural_of.get(word, "") if plural else ""
        lines.append(f"{word}\t{dominant}\t{freq(word):g}\t\t{singular}\n")
    return lines, genders | GENDER_OVERRIDES, ipas, spellings


def course_verbs() -> set[str]:
    """The infinitives the German course's verb cards conjugate: a card's verb is its
    last word (sich waschen, Rad fahren -> waschen, fahren)."""
    pack = PACKS["de"]
    cards = (
        v.fr
        for lv in pack.levels
        for v in load_level_vocab(pack.content_root, lv).values()
        if v.pos == "verb"
    )
    return {fr.split(" ")[-1].lower() for fr in cards}


def conj(src: Path) -> dict[str, list[str]]:
    """{infinitive: its six present forms} for every verb seen at least MIN_FREQ per
    million words, all its forms counted together, and every verb the course
    conjugates however rare."""
    keep = course_verbs()
    rows: dict[str, list[str]] = {}
    for d in _entries(src):
        word = d["word"]
        if d.get("pos") != "verb" or word in rows or not word.endswith(INFINITIVES):
            continue
        forms = {f["form"] for f in d.get("forms", []) if _WORD.match(f["form"])}
        if sum(map(freq, forms | {word})) < MIN_FREQ and word not in keep:
            continue
        seen = lambda _, form: freq(form)  # noqa: E731
        present = conjugation(d, seen, reflexive=_NO_REFLEXIVE, skip=CONJ_SKIP)
        if present is not None:
            rows[word] = present
    return rows


def _lowercase(found: dict) -> dict:
    """`collect`'s entries keyed by lowercase word: Hund -> hund; Essen and essen
    become one word with a noun and a verb."""
    out: dict[tuple[str, str], list] = {}
    for (word, pos), entries in found.items():
        out.setdefault((word.lower(), pos), []).extend(entries)
    return out


def main(src: Path) -> None:
    forms, gender, ipas, spellings = forms_gender_ipa(src)
    with gzip.open(DATA / "de_forms.tsv.gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.writelines(forms)
    print(f"{len(forms)} forms", file=sys.stderr)

    header = (
        "# German noun gender table, the source enrich.resolve_gender trusts.\n"
        "# Format: <word><TAB><m|f|n>. Word is lowercase, umlauts kept, no article.\n"
        "# Generated from Wiktionary (kaikki.org) noun heads by scripts/build_lexicon_de.py;\n"
        "# a noun of several genders gets its first standard one. Wiktionary is CC BY-SA 4.0.\n"
    )
    lines = [f"{w}\t{g}\n" for w, g in sorted(gender.items())]
    (DATA / "de_gender.tsv").write_text(header + "".join(lines), encoding="utf-8")
    print(f"{len(lines)} genders", file=sys.stderr)

    with gzip.open(DATA / "de_ipa.tsv.gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.writelines(f"{w}\t{ipa}\n" for w, ipa in sorted(ipas.items()))
    print(f"{len(ipas)} ipa", file=sys.stderr)

    common_lower = gl.common_words(DATA / "de_forms.tsv.gz", MIN_FREQ)
    common = {w for w in spellings if w.lower() in common_lower}
    collect = functools.partial(gl.collect, src, "de", common, infinitives=INFINITIVES)
    found = _lowercase(collect(skip=skip))
    rows = conj(src)
    # A verb's reflexive sense is its own row: sich freuen "to be glad".
    reflexive = _lowercase(
        collect(skip=lambda tags: "reflexive" not in tags or skip(tags - {"reflexive"}))
    )
    for (word, pos), entries in reflexive.items():
        first = [(g, {0: senses[0]}) for g, senses in entries if senses.get(0)]
        if pos == "verb" and word in rows and first:
            found.setdefault((f"sich {word}", pos), first)
    # A noun's gender is the gender table's (Wiktionary's sense tags have no neuter row).
    for (word, pos), entries in found.items():
        if pos == "noun" and word in gender:
            entries[0] = (gender[word], entries[0][1])
    # A verb before its nominalised infinitive (essen before das Essen, always neuter),
    # but a noun of its own before a verb spelled alike (der Regen before regen).
    order = (
        {(w, "verb"): 1.0 for w in rows}
        | {(w, "noun"): 2.0 for w in rows if gender.get(w) in ("m", "f")}
        | dict.fromkeys(OVERRIDES, 3.0)
    )  # a hand-checked row is the word's usual reading
    gl.write(found, DATA / "de_gloss.tsv.gz", overrides=OVERRIDES, freq=order)

    with gzip.open(DATA / "de_conj.tsv.gz", "wt", encoding="utf-8", compresslevel=9) as out:
        for word, present in sorted(rows.items()):
            out.write("\t".join((word, *present)) + "\n")
    print(f"{len(rows)} verbs", file=sys.stderr)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

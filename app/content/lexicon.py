"""Word forms (`data/<code>_forms.tsv.gz`: French from Lexique383, built by
scripts/build_forms_table.py; Spanish from Wiktionary and wordfreq, built by
scripts/build_lexicon_es.py): each spelling's usual part of speech and frequency.

The lookup uses it to correct the local model where it is reliably wrong:
  - `respell` puts accents where French puts them (coté -> côté, chausseé -> chaussée)
    and writes the œ ligature (boeuf -> bœuf),
  - `pos` stops an inflected adjective or a preposition being called a noun (grandes,
    pendant), which would otherwise get a gender stamped on it (QA 1000),
  - `form_note` says which inflected form an adjective is (grandes -> "f. pl."),
  - `singular` makes a plural noun the word a card is for (livres -> livre).
"""

from __future__ import annotations

import functools
import gzip
import re
import unicodedata
from pathlib import Path

from app.lang import current_pack

_WORDS = re.compile(r"[^\W\d_]+")
_TOKENS = re.compile(r"([\s'’-]+)")
_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})
# French writes œ before u and il (bœuf, cœur, vœu, œil); Lexique spells it out.
_OE = re.compile(r"(o)e(?=u|il)", re.I)
# A spelling at least this many times rarer than its accent variant is a misspelling.
_RARER = 20
# What a "noun" from the model may really be. Never a verb or pronoun: été (summer) and
# personne (person) are mostly verb / pronoun in running text, yet a learner means the noun.
_NOT_NOUNS = {"adjective", "adverb", "preposition", "conjunction"}
# Lexique's reading wins over any model pos but a verb or pronoun (derrière was an
# "adjective", chez an "adverb"): these words are closed classes with no other use.
_FUNCTION_WORDS = {"preposition", "conjunction"}
# A plural stays a plural (vacances, lunettes, cheveux) unless its singular is at least
# this common relative to it: French mostly means the plural word itself.
_PLURAL_WORD = 4


def fold(word: str) -> str:
    """Accent-free, ligature-free spelling: the key accent variants share. Letters the
    pack keeps stay (Spanish ñ: año and ano are two words)."""
    keep = current_pack().lexis.fold_keeps
    word = unicodedata.normalize("NFC", word.lower().translate(_LIGATURES))
    return "".join(c if c in keep else _strip(c) for c in word)


@functools.cache
def _strip(c: str) -> str:
    return "".join(m for m in unicodedata.normalize("NFD", c) if unicodedata.category(m) != "Mn")


def _forms() -> tuple[dict[str, tuple[str, float, str, str]], dict[str, str]]:
    """({form: (pos, frequency, adjective form note, singular)}, {key: most frequent
    form with that key}) — empty for a language pack with no lexicon."""
    return _load(current_pack().lexicon_path("forms.tsv.gz"))


@functools.cache
def _load(path: Path | None) -> tuple[dict[str, tuple[str, float, str, str]], dict[str, str]]:
    forms: dict[str, tuple[str, float, str, str]] = {}
    best: dict[str, str] = {}
    if path and path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                form, pos, freq, note, singular = line.rstrip("\n").split("\t")
                forms[form] = (pos, float(freq), note, singular)
                k = fold(form)
                if k not in best or forms[best[k]][1] < forms[form][1]:
                    best[k] = form
    return forms, best


def _respell_word(word: str) -> str:
    forms, best = _forms()
    low = word.lower()
    if low in current_pack().lexis.keep_as_typed:
        return word
    top = best.get(fold(low))
    if not top or top == low.translate(_LIGATURES):  # Lexique spells cœur "coeur"
        return word
    known = forms.get(low)
    if known and known[1] * _RARER > forms[top][1]:
        return word
    return top[0].upper() + top[1:] if word[:1].isupper() else top


def respell(text: str) -> str:
    """`text` with each word's accents as French usually writes them: an unknown or far
    rarer spelling gives way to its common accent variant (rez-de-chausseé ->
    rez-de-chaussée), and oe is written œ where French does (boeuf -> bœuf, QA 1082).
    Same letters otherwise, so the lookup slug never changes."""
    text = "".join(
        part if i % 2 else _respell_word(part) for i, part in enumerate(_TOKENS.split(text))
    )
    if not current_pack().lexis.oe_ligature:
        return text
    return _OE.sub(lambda m: "Œ" if m.group(1) == "O" else "œ", text)


def _entry(word: str) -> tuple[str, float, str, str]:
    return _forms()[0].get(word.strip().lower().translate(_LIGATURES), ("", 0.0, "", ""))


def usual_pos(word: str) -> str:
    """The part of speech French mostly uses `word` as, "" when no reading dominates."""
    return _entry(word)[0]


def frequency(word: str) -> float:
    """Occurrences per million words (films + books); 0 for a spelling Lexique lacks."""
    return _entry(word)[1]


def known(word: str) -> bool:
    """True for a spelling Lexique has (or one it lacks but French writes: du, des)."""
    return frequency(word) > 0 or word.lower() in current_pack().lexis.keep_as_typed


def known_share(text: str) -> float:
    """The share of `text`'s words the lexicon has: ~0.9 for text in the language, ~0.3
    for another language's (a few cognates and names), so it tells which one it is."""
    words = _WORDS.findall(text)
    return sum(known(w) for w in words) / len(words) if words else 0.0


def form_note(word: str) -> str:
    """ "f.", "pl." or "f. pl." for an inflected adjective form (grandes), else ""."""
    return _entry(word)[2]


def singular(word: str) -> str:
    """The singular a plural noun is a form of (livres -> livre, yeux -> œil, QA 1164), or
    `word` itself: a word that's no plural noun, or a plural French means in its own right
    (vacances is no "vacancy")."""
    _, freq, _, one = _entry(word)
    if not one or frequency(one) * _PLURAL_WORD < freq:
        return word
    return respell(one)


def pos(word: str, model_pos: str, *, article: bool = False) -> str:
    """The model's part of speech, unless it called a word a noun that French almost
    always uses as something else (grandes -> adjective, pendant -> preposition), or a
    preposition or conjunction it called anything else (derrière, chez). A typed article
    (le pas) says noun."""
    usual = usual_pos(word)
    if article and model_pos in ("", "noun"):
        return "noun"
    if (model_pos in ("", "noun") and usual in _NOT_NOUNS) or (
        usual in _FUNCTION_WORDS and model_pos not in ("verb", "pronoun")
    ):
        return usual
    return model_pos or usual

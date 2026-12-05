"""German lexicon tables (app/content/data/de_*, built by scripts/build_lexicon_de.py):
genders with a neuter, separable verbs, and lookup that refuses a word German lacks."""

from __future__ import annotations

import asyncio

import pytest

from app.config.settings import get_settings
from app.content import conjugation, dictionary, lexicon
from app.content import enrich as E
from app.lang import PACKS


@pytest.fixture
def german(monkeypatch):
    """Run the test under the German pack (LANGUAGE=de)."""
    monkeypatch.setenv("LANGUAGE", "de")
    get_settings.cache_clear()
    yield PACKS["de"]
    monkeypatch.delenv("LANGUAGE")
    get_settings.cache_clear()


def test_german_reads_its_own_tables(german):
    assert german.lexicon_path("forms.tsv.gz").name == "de_forms.tsv.gz"
    assert german.lexicon_path("gender.tsv").is_file()


def test_german_nouns_have_three_genders_neuter_included(german):
    table = E.gender_table()
    assert [table.get(w) for w in ("hund", "katze", "mädchen", "haus")] == ["m", "f", "n", "n"]
    assert table.get("Mädchen") == "n"  # a noun is capitalised; the key is lowercase


def test_german_words_get_their_meaning_and_gender(german):
    assert dictionary.entry("hund") == {
        "fr": "hund",
        "en": "dog, hound",
        "pos": "noun",
        "gender": "m",
    }
    assert dictionary.entry("Mädchen")["gender"] == "n"
    assert dictionary.entry("essen")["en"].startswith("to eat")  # the verb before das Essen
    assert dictionary.entry("sich freuen")["en"].startswith("to be glad")
    assert dictionary.entry("chien") is None  # never the French table


def test_german_separable_verb_keeps_its_particle(german):
    table = conjugation._table()
    assert table["aufstehen"] == (
        "stehe auf",
        "stehst auf",
        "steht auf",
        "stehen auf",
        "steht auf",
        "stehen auf",
    )
    assert table["waschen"][:3] == ("wasche", "wäschst", "wäscht")


def test_german_lexicon_knows_its_forms(german):
    assert lexicon.known("Häuser") and lexicon.known("stehe")
    assert not lexicon.known("fromage")
    assert lexicon.singular("häuser") == "haus"


def test_german_refuses_a_word_the_lexicon_does_not_know(german, monkeypatch):
    async def guess(router, lemma, **kw):  # the model glosses anything it is given
        return {"en": "house", "pos": "noun", "gender": "n"}, None

    monkeypatch.setattr(E, "propose", guess)
    monkeypatch.setattr(dictionary, "_entries", lambda: {})  # drive the model path
    monkeypatch.setattr(dictionary, "_spellings", lambda: {})

    def enrich(word):
        return asyncio.run(E.enrich(object(), word))[0]

    assert enrich("fromage") is None and enrich("bonjour") is None
    assert enrich("haus").en == "house"


def test_german_lookup_capitalises_a_noun_and_only_a_noun(german):
    def enrich(word):
        return asyncio.run(E.enrich(None, word))[0]

    assert enrich("hund").fr == "Hund"
    assert enrich("das mädchen").fr == "Mädchen"
    assert enrich("essen").fr == "essen"  # the verb, not das Essen
    assert enrich("schnell").fr == "schnell"

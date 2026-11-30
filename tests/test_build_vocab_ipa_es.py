"""Spanish rule-based IPA (scripts/build_vocab_ipa_es.py): spelling rules, glides,
syllabification and stress, on words whose transcription is not in doubt."""

from __future__ import annotations

import pytest

from scripts.build_vocab_ipa_es import ipa

KNOWN = {
    "perro": "ˈpero",  # rr is the trill
    "pero": "ˈpeɾo",  # r is the tap
    "ciudad": "θjuˈdad",  # distinción; iu: the first weak vowel glides; ends in d
    "guitarra": "giˈtara",  # gui: silent u
    "pingüino": "pinˈgwino",  # ü is sounded
    "llave": "ˈʝabe",  # yeísmo; v is b
    "yo": "ʝo",
    "niño": "ˈniɲo",
    "jamón": "xaˈmon",  # written accent wins over the n rule
    "quince": "ˈkinθe",  # qu: silent u; ce is θe
    "examen": "ekˈsamen",  # x is ks; ends in n: penultimate stress
    "árbol": "ˈaɾbol",  # ends in l, but the accent marks the first syllable
    "café": "kaˈfe",
    "general": "xeneˈɾal",  # ge is xe; ends in l: final stress
    "hablar": "aˈblaɾ",  # silent h; bl is an onset cluster
    "leche": "ˈletʃe",
    "hoy": "oj",  # final y is a vowel, here a glide
    "bueno": "ˈbweno",
    "día": "ˈdia",  # an accented weak vowel breaks the diphthong
    "teatro": "teˈatɾo",  # two strong vowels: hiatus
    "dieciséis": "djeθiˈsejs",
    "alrededor": "alredeˈdoɾ",  # r after l is the trill
    "méxico": "ˈmexiko",  # the exception table
}


@pytest.mark.parametrize("word,expected", KNOWN.items())
def test_known_words(word, expected):
    assert ipa(word) == expected


def test_phrases_transcribe_word_by_word_and_leave_monosyllables_unmarked():
    assert ipa("el perro") == "el ˈpero"
    assert ipa("buenos días") == "ˈbwenos ˈdias"
    assert ipa("por favor") == "poɾ faˈboɾ"
    assert ipa("qué tal") == "ke tal"


def test_case_and_punctuation_do_not_change_the_sound():
    assert ipa("España") == ipa("españa") == "esˈpaɲa"
    assert ipa("¡Hola!") == "ˈola"

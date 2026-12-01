"""German vocab IPA (scripts/build_vocab_ipa_de.py): Wiktionary's IPA made broad, then
compounds of known words, then spelling rules, on a fixture of common A1 words."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

from scripts import build_vocab_ipa_de as B

FIXTURE = Path(__file__).parent / "fixtures" / "content-de"

KNOWN = {
    "der Hund": "deːɐ hʊnt",
    "das Mädchen": "das ˈmɛːtçən",
    "die Straße": "diː ˈʃtʁaːsə",
    "der Käse": "deːɐ ˈkɛːzə",
    "der Weg": "deːɐ veːk",
    "die Tür": "diː tyːɐ",
    "die Mutter": "diː ˈmʊtɐ",
    "der Bahnhof": "deːɐ ˈbaːnhoːf",
    "die Jahreszeit": "diː ˈjaːʁəstsaɪt",
    "aufstehen": "ˈaʊfʃteːən",
    "sich waschen": "zɪç ˈvaʃən",
    "vielleicht": "fiˈlaɪçt",
}


@pytest.mark.parametrize("word", KNOWN)
def test_known_words(word):
    assert B.ipa(word) == KNOWN[word]


@pytest.mark.parametrize(
    ("raw", "broad"),
    [
        ("/ˈʃtʁaːsə/", "ˈʃtʁaːsə"),  # slashes off
        ("[ˈvaʃn̩]", "ˈvaʃən"),  # syllabic n spelled out
        ("/ˈaʊ̯fˌʃteːən/", "ˈaʊfʃteːən"),  # no diacritics or secondary stress
        ("/ˈau̯fˌʃteːən/", "ˈaʊfʃteːən"),  # one spelling of each diphthong
        ("/deːr/", "deːɐ"),  # vocalised r
        ("/ˈmʊtər/", "ˈmʊtɐ"),
        ("/ˈlɔɪ.tə/ [ˈlɔe̠.t(ʰ)ə]", "ˈlɔʏtə"),  # the first transcription only
        ("/ˈʔa(ː)bɐ/", "ˈabɐ"),  # no glottal stop or optional sound
        ("/ˈbʁiːf/", "bʁiːf"),  # a monosyllable has no stress mark
        ("/ˈɡʊt/", "gʊt"),
    ],
)
def test_broad(raw, broad):
    assert B.broad(raw) == broad


def test_the_table_is_looked_up_as_spelled_then_in_the_other_case():
    assert B.known("Weg") == "veːk" and B.known("weg") == "vɛk"  # two words
    assert B.known("hund") == "hʊnt"  # a noun typed lowercase
    assert B.known("Zxqv") == ""


def test_compounds_are_built_from_known_words():
    assert B.compound("hundehaus") == "ˈhʊndəhaʊs"  # link -e-, the d voiced again
    assert B.compound("kinderzimmer") == "ˈkɪndɐtsɪmɐ"
    assert B.compound("zxqvhaus") == ""
    assert B.word_ipa("Hundehaus") == ("ˈhʊndəhaʊs", "compound")


@pytest.mark.parametrize(
    "word",
    ["Hund", "Katze", "Straße", "Tag", "Brot", "Tisch", "Sonne", "fahren", "gehen", "Zimmer"]
    + ["Uhr", "Abend", "Kuh", "Butter", "Polizei", "Information", "studieren", "Bäckerei"],
)
def test_rules_agree_with_wiktionary_on_regular_words(word):
    assert B.rules(word) == B.known(word)


def test_the_fixture_resolves_from_wiktionary():
    counts = B.report(FIXTURE)
    assert sum(counts.values()) >= 80
    assert counts["rules"] == 0


def test_write_puts_ipa_after_the_word(tmp_path):
    shutil.copytree(FIXTURE, tmp_path, dirs_exist_ok=True)
    assert B.write(tmp_path) == 1
    cards = yaml.safe_load((tmp_path / "a1" / "vocab" / "de-fixture.yaml").read_text())
    assert len(cards) >= 40
    assert {c["de"]: c["ipa"] for c in cards}["der Hund"] == "deːɐ hʊnt"
    assert B.write(tmp_path) == 0  # a second run changes nothing

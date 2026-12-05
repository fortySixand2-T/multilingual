"""The German coverage matcher sees a headword in the forms German text uses:
conjugated, split from its particle, as a participle, inside a compound, and a
phrase inflected or reordered -- while the French guards still hold."""

from __future__ import annotations

import pytest

from scripts import check_content


@pytest.fixture
def shown(german, monkeypatch):
    monkeypatch.setattr(check_content, "LEXIS", check_content.current_pack().lexis)
    check_content._infinitives.cache_clear()
    yield lambda word, text: check_content.shown_in_lesson(
        check_content.norm(word), check_content.norm(text)
    )
    check_content._infinitives.cache_clear()


@pytest.mark.parametrize(
    ("word", "text"),
    [
        ("anschließen", "Er schließt das Kabel am Abend an."),
        ("anschließen", "Es ist leicht, das Gerät anzuschließen."),
        ("einkaufen", "Wir haben schon eingekauft."),
        ("bezahlen", "Die Rechnung ist bezahlt."),
        ("Abrechnung", "Prüfen Sie Ihre Gehaltsabrechnung."),
        ("Hygiene", "Gute Schlafhygiene hilft."),
        ("Anzeige erstatten", "Sie erstattet morgen bei der Polizei Anzeige."),
        ("psychische Gesundheit", "Es geht um die psychischen Gesundheit der Kinder."),
        ("sich kümmern", "Ich kümmere mich darum."),
        ("CO2-Fußabdruck", "Ihr CO2-Fußabdruck ist klein."),
    ],
)
def test_german_forms_count(shown, word, text):
    assert shown(word, text)


@pytest.mark.parametrize(
    ("word", "text"),
    [
        ("anschließen", "Er schließt die Tür."),  # no particle: schließen, not anschließen
        ("Anzeige erstatten", "Die Anzeige war groß. " + "x " * 12 + "Wir erstatten Kosten."),
        ("Hund", "Die Hundertjährige lacht."),  # short words never match a compound tail
    ],
)
def test_german_lookalikes_do_not(shown, word, text):
    assert not shown(word, text)

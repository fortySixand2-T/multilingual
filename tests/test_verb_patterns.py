"""Verb patterns (content/<lvl>/verb_patterns.yaml): each verb with its preposition."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.content.loader import ContentError, load_level_vocab
from app.content.models import VerbPattern
from scripts.check_content import check_verb_patterns

CONTENT = Path(__file__).resolve().parents[1] / "content"


def test_a_verb_card_carries_its_patterns():
    vocab = load_level_vocab(CONTENT, "a1")
    assert [p.fr for p in vocab["essayer"].patterns] == ["essayer de + inf.", "essayer qqch"]
    assert vocab["chien"].patterns == []


def test_patterns_must_name_a_verb_of_the_level(tmp_path):
    (tmp_path / "a1" / "vocab").mkdir(parents=True)
    (tmp_path / "a1" / "vocab" / "w.yaml").write_text(
        "- {id: chien, fr: chien, en: dog, pos: noun, tags: [animals]}\n"
    )
    (tmp_path / "a1" / "verb_patterns.yaml").write_text(
        'chien: [{fr: "chien de", en: x, ex: "y", ex_en: z}]\n'
    )
    with pytest.raises(ContentError, match="not a verb"):
        load_level_vocab(tmp_path, "a1")


def _check(fr: str, *patterns: tuple[str, str]) -> list[str]:
    word = SimpleNamespace(
        fr=fr, patterns=[VerbPattern(fr=p, en="-", ex=ex, ex_en="-") for p, ex in patterns]
    )
    failures: list[str] = []
    check_verb_patterns("a1", SimpleNamespace(vocab={"v": word}), failures.append)
    return failures


def test_check_accepts_a_pattern_its_example_shows():
    assert _check("dire", ("dire à qqn de + inf.", "Il m'a dit de rester.")) == []
    assert _check("agir", ("s'agir de qqch (il s'agit de)", "Il s'agit du logement.")) == []
    assert _check("vouloir", ("vouloir + inf.", "Je veux partir.")) == []


def test_check_catches_a_wrong_verb_and_a_missing_preposition():
    [wrong_verb] = _check("parler", ("penser à qqn", "Je pense à toi."))
    assert "does not start with" in wrong_verb
    [no_prep] = _check("parler", ("parler à qqn", "Il a parlé hier."))  # "a" is not "à"
    assert "uses none of ['à']" in no_prep

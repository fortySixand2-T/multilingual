"""The similarity gates between French and its twins (scripts/check_parity.py) and
each twin's content invariants, as CI gates."""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest

from app.lang import PACKS, get_pack
from scripts.check_parity import (
    check_drift,
    check_layout,
    check_prompts,
    counts,
    french_prompts,
    levels,
)

# Every pack other than French; each is gated once it has authored a level.
TWINS = sorted(c for c in PACKS if c != "fr")


def test_twin_layout_is_the_french_layout():
    assert check_layout() == []


def test_every_french_prompt_has_a_twin_sibling():
    assert check_prompts() == []


def test_no_code_branches_on_a_language_code():
    assert check_drift() == []


@pytest.mark.parametrize("code", TWINS)
def test_every_twin_level_loads(code):
    root = PACKS[code].content_root
    failures = [f for lvl in levels(root) for f in counts(root, lvl)[1]]
    assert failures == []


@pytest.mark.parametrize("code", TWINS)
def test_twin_content_passes_every_french_invariant(code):
    """check_content.py binds its pack at import, so run it fresh under the pack."""
    if not levels(PACKS[code].content_root):
        pytest.skip(f"no {code} level authored yet")
    env = {**os.environ, "LANGUAGE": code, "PYTHONPATH": os.getcwd()}
    run = subprocess.run(
        [sys.executable, "scripts/check_content.py"], env=env, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_french_ids_are_unprefixed_and_twin_ids_are_owned():
    fr, es, de = get_pack("fr"), get_pack("es"), get_pack("de")
    assert fr.owns_id("chien") and fr.owns_id("animals-01.e1")
    assert es.owns_id("es_perro") and es.owns_id("es-animals-01.e1")
    assert not es.owns_id("perro") and not es.owns_id("espana")
    assert de.owns_id("de_hund") and de.owns_id("de-animals-01.e1")
    assert not de.owns_id("hund") and not de.owns_id("es_perro") and not de.owns_id("deutsch")


@pytest.mark.parametrize("code,word", [("es", "el perro"), ("de", "der Hund")])
def test_twin_vocab_spells_its_word_field_by_code(code, word):
    from app.content.models import Vocab

    v = Vocab.model_validate({"id": f"{code}_x", code: word, "en": "dog"})
    assert v.fr == word and v.model_dump()["fr"] == word


def test_only_german_has_a_neuter():
    assert get_pack("de").noun_genders == ("m", "f", "n", "mf")
    assert "n" not in get_pack("fr").noun_genders + get_pack("es").noun_genders


@pytest.mark.parametrize("code", TWINS)
def test_twin_prompts_keep_french_placeholders(code):
    """Every French LLM prompt has the twin's sibling that keeps its template
    placeholders ({level}…), the JSON keys the code parses, and the `keys` it
    whitelists (the grader's grammar references)."""
    pack = PACKS[code]
    if not pack.levels:
        pytest.skip(f"no {code} level authored yet")

    def marks(text: str) -> set[str]:
        return {
            *re.findall(r"\{[a-z_]+\}", text),
            *re.findall(r'"([a-z_]+)":', text),
            *re.findall(r"`([a-z][a-z_-]*)`", text),
        }

    french = french_prompts()
    assert french
    for fr in french:
        twin = pack.prompt_path(fr)
        assert twin.is_file(), f"{twin} is missing"
        missing = marks(fr.read_text(encoding="utf-8")) - marks(twin.read_text(encoding="utf-8"))
        assert not missing, f"{twin} drops {sorted(missing)}"


def test_every_pack_labels_the_same_ui_strings():
    """The SPA reads pack.ui keys by name (web/src/language.tsx), so a key one pack
    lacks would render as blank text in that language's app."""
    keys = {code: set(pack.ui) for code, pack in PACKS.items()}
    assert len({frozenset(k) for k in keys.values()}) == 1, keys

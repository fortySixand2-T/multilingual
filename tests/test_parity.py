"""The French/Spanish similarity gates (scripts/check_parity.py) and the Spanish
content invariants, as CI gates."""

from __future__ import annotations

import os
import re
import subprocess
import sys

from app.lang import PACKS, REPO_ROOT, get_pack
from scripts.check_parity import check_drift, check_layout, check_prompts, counts, levels


def test_spanish_layout_is_the_french_layout():
    assert check_layout() == []


def test_every_french_prompt_has_a_spanish_sibling():
    assert check_prompts() == []


def test_no_code_branches_on_a_language_code():
    assert check_drift() == []


def test_every_spanish_level_loads():
    es = PACKS["es"].content_root
    failures = [f for lvl in levels(es) for f in counts(es, lvl)[1]]
    assert failures == []


def test_spanish_content_passes_every_french_invariant():
    """check_content.py binds its pack at import, so run it fresh as Spanish."""
    if not levels(PACKS["es"].content_root):
        return  # nothing authored yet
    env = {**os.environ, "LANGUAGE": "es", "PYTHONPATH": os.getcwd()}
    run = subprocess.run(
        [sys.executable, "scripts/check_content.py"], env=env, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_french_ids_are_unprefixed_and_spanish_ids_are_owned():
    fr, es = get_pack("fr"), get_pack("es")
    assert fr.owns_id("chien") and fr.owns_id("animals-01.e1")
    assert es.owns_id("es_perro") and es.owns_id("es-animals-01.e1")
    assert not es.owns_id("perro") and not es.owns_id("espana")


def test_spanish_vocab_spells_its_word_field_es():
    from app.content.models import Vocab

    v = Vocab.model_validate({"id": "es_perro", "es": "el perro", "en": "dog"})
    assert v.fr == "el perro" and v.model_dump()["fr"] == "el perro"


def test_spanish_prompts_keep_french_placeholders():
    """Every French LLM prompt has an `es/` sibling that keeps its template
    placeholders ({level}…), the JSON keys the code parses, and the `keys` it
    whitelists (the grader's grammar references)."""

    def marks(text: str) -> set[str]:
        return {
            *re.findall(r"\{[a-z_]+\}", text),
            *re.findall(r'"([a-z_]+)":', text),
            *re.findall(r"`([a-z][a-z_-]*)`", text),
        }

    french = list((REPO_ROOT / "app").glob("*/prompts/*.md"))
    assert french
    for fr in french:
        es = fr.parent / "es" / fr.name
        assert es.is_file(), f"{es.relative_to(REPO_ROOT)} is missing"
        missing = marks(fr.read_text(encoding="utf-8")) - marks(es.read_text(encoding="utf-8"))
        assert not missing, f"{es.relative_to(REPO_ROOT)} drops {sorted(missing)}"


def test_every_pack_labels_the_same_ui_strings():
    """The SPA reads pack.ui keys by name (web/src/language.tsx), so a key one pack
    lacks would render as blank text in that language's app."""
    keys = {code: set(pack.ui) for code, pack in PACKS.items()}
    assert len({frozenset(k) for k in keys.values()}) == 1, keys

"""Each language keeps its own deck set: no card, lesson, task or audio file is shared
between language packs, and every prefixed pack's ids carry its prefix. Mirroring the
French skeleton (same deck topics, same file names) is intended; sharing data is not."""

from __future__ import annotations

from itertools import combinations
from pathlib import Path

import pytest
import yaml

from app.lang import PACKS


def _ids(root: Path) -> set[str]:
    out: set[str] = set()
    for f in root.glob("*/*/*.yaml"):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        for row in data if isinstance(data, list) else [data]:
            if isinstance(row, dict) and isinstance(row.get("id"), str):
                out.add(row["id"])
    return out


def _audio(root: Path) -> set[str]:
    return {p.name for p in root.glob("*/audio/**/*") if p.is_file()}


PAIRS = list(combinations(sorted(PACKS), 2))


def test_every_pack_has_its_own_content_tree():
    dirs = [PACKS[c].content_root.resolve() for c in PACKS]
    assert len(set(dirs)) == len(dirs)


@pytest.mark.parametrize("a,b", PAIRS)
def test_no_content_id_is_shared_between_languages(a, b):
    shared = _ids(PACKS[a].content_root) & _ids(PACKS[b].content_root)
    assert not shared, f"{a}/{b} share ids: {sorted(shared)[:10]}"


@pytest.mark.parametrize("a,b", PAIRS)
def test_no_audio_file_is_shared_between_languages(a, b):
    shared = _audio(PACKS[a].content_root) & _audio(PACKS[b].content_root)
    assert not shared, f"{a}/{b} share audio files: {sorted(shared)[:10]}"


@pytest.mark.parametrize("code", [c for c in PACKS if PACKS[c].id_prefix])
def test_prefixed_pack_ids_all_carry_the_prefix(code):
    stray = [i for i in _ids(PACKS[code].content_root) if not PACKS[code].owns_id(i)]
    assert not stray, f"{code} ids without its prefix: {sorted(stray)[:10]}"

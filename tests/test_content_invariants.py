"""Runs scripts/check_content.py in CI, so the authoring checklist is enforced.

The checker is the single place the content rules live; this file exists only to
make them a build gate. A new level is picked up automatically.
"""

from __future__ import annotations

import pytest

from scripts import check_content
from scripts.check_content import CONTENT_ROOT, check_global, check_level

LEVELS = sorted(p.parent.name for p in CONTENT_ROOT.glob("*/path.yaml"))


@pytest.mark.parametrize("level", LEVELS)
def test_level_content_is_well_formed(level):
    failures = check_level(level)
    assert not failures, "\n".join(["", *(f"  - {f}" for f in failures)])


def test_ids_that_are_database_keys_are_globally_unique():
    failures = check_global(LEVELS)
    assert not failures, "\n".join(["", *(f"  - {f}" for f in failures)])


def test_coverage_gate_names_the_uncovered_headwords(monkeypatch):
    monkeypatch.setattr(check_content, "comprehension_blob", lambda level: "")
    problems = []
    check_content.check_comprehension_covers_vocab(
        "b1", check_content._load("b1")[0], problems.append
    )
    assert len(problems) == 1
    assert "uncovered: " in problems[0] and "permettre de" in problems[0]


def test_match_pairs_with_a_duplicated_right_hand_text_is_flagged():
    """QA 1215: two identical tiles can't be told apart."""
    from types import SimpleNamespace

    ex = SimpleNamespace(
        id="l.e1",
        type="match_pairs",
        pairs=[["el residuo", "waste"], ["el desperdicio", "waste"], ["el reciclaje", "recycling"]],
    )
    bundle = SimpleNamespace(lessons={"l": SimpleNamespace(exercises=[ex])})
    problems: list[str] = []
    check_content.check_exercise_shapes("b1", bundle, problems.append)
    assert len(problems) == 1 and "'waste'" in problems[0]

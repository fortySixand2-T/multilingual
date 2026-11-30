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


ES_ROOT = CONTENT_ROOT.parent / "content-es"


def _yaml(path):
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_spanish_lesson_titles_are_unique_per_level():
    """QA 1283: two A1 lessons were both "Places in town" in the Path."""
    for level in sorted(p.name for p in ES_ROOT.iterdir() if (p / "lessons").is_dir()):
        titles = [_yaml(f)["title"] for f in sorted((ES_ROOT / level / "lessons").glob("*.yaml"))]
        dupes = sorted({t for t in titles if titles.count(t) > 1})
        assert not dupes, f"{level}: {dupes}"


def test_a1_practice_mocks_ask_only_short_writing_tasks():
    """QA 1285: an A1 learner can't write the 150-250 word Section B essay."""
    tasks = {}
    for f in (ES_ROOT / "a1" / "writing").glob("*.yaml"):
        d = _yaml(f)
        tasks[d["id"]] = d
    for f in sorted((ES_ROOT / "a1" / "exam").glob("es-mock-*.yaml")):
        for section in _yaml(f)["sections"]:
            for task_id in section.get("writing_task_ids", []):
                assert tasks[task_id]["max_words"] <= 100, f"{f.name}: {task_id}"

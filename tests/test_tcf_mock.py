"""TCF Canada listening mock: the mock keeps the recorded exam pattern
(docs/exam-patterns/tcf-canada.yaml), scores on the TCF scale, and is graded in-exam."""

import asyncio
import tempfile
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.comprehension.tables  # noqa: F401
import app.exam.tables  # noqa: F401
import app.progress.models  # noqa: F401
from app.api.auth import get_current_user
from app.comprehension.loader import load_sets
from app.comprehension.models import ComprehensionSet
from app.comprehension.sync import sync_sets
from app.db.session import get_session
from app.exam.clb import nclc_from_tcf_listening, tcf_points
from app.exam.loader import ExamError, load_blueprints
from app.exam.models import ExamBlueprint
from app.exam.sync import sync_blueprints
from app.main import create_app
from app.users.models import Base
from scripts.gen_audio import TCF_SPEAKERS, tcf_lines

REPO = Path(__file__).resolve().parents[1]
CONTENT_ROOT = REPO / "content"
PATTERN = yaml.safe_load((REPO / "docs/exam-patterns/tcf-canada.yaml").read_text())
RULES = PATTERN["mock"]["listening"]
SETS = load_sets(CONTENT_ROOT, "tcf")
(BLUEPRINT,) = load_blueprints(CONTENT_ROOT, "tcf").values()
(SECTION,) = BLUEPRINT.sections
ITEMS = [SETS[sid] for sid in SECTION.comprehension_set_ids]


# --- the mock keeps the pattern ----------------------------------------------


def test_mock_has_the_pattern_length_and_timing():
    assert BLUEPRINT.format == "tcf" and SECTION.skill == "listening"
    assert len(ITEMS) == RULES["items"]
    assert SECTION.time_limit_seconds == RULES["duration_minutes"] * 60
    assert sorted(SETS) == sorted(SECTION.comprehension_set_ids)  # no orphan items


def test_every_recording_has_one_four_choice_question_heard_once():
    for cs in ITEMS:
        assert cs.exam == "tcf" and cs.skill == "listening", cs.id
        assert len(cs.questions) == RULES["questions_per_recording"], cs.id
        (q,) = cs.questions
        assert len(set(q.options)) == RULES["choices_per_question"], cs.id
        assert cs.allow_replay is RULES["replay"], cs.id
        assert q.explain, cs.id


def test_scripts_announce_the_number_then_document_then_spoken_question():
    for n, cs in enumerate(ITEMS, 1):
        lines = tcf_lines(cs.script)  # raises on a document line with no speaker label
        assert lines[0][1] == f"Question {n}.", cs.id
        assert lines[-1][1] == cs.questions[0].prompt, cs.id
        assert len(lines) >= 3, cs.id  # at least one document line
        assert all(" : " in ln for ln in cs.script.strip().splitlines()[1:-1]), cs.id


def test_difficulty_climbs_through_the_bands_in_order():
    expected = [band for band, count in RULES["bands"].items() for _ in range(count)]
    assert [cs.difficulty for cs in ITEMS] == expected


def test_every_item_has_its_audio():
    for cs in ITEMS:
        assert (CONTENT_ROOT / cs.audio_ref).is_file(), f"{cs.id}: run gen_audio.py tcf"


def test_speakers_are_the_documented_ones():
    assert set(TCF_SPEAKERS) == {"Femme", "Homme", "Femme 2", "Homme 2"}
    for label in TCF_SPEAKERS:
        assert label in RULES["script_shape"]


# --- model rules ----------------------------------------------------------------


def _item(**over):
    base = dict(
        id="x",
        level="tcf",
        skill="listening",
        exam="tcf",
        difficulty="a1",
        title="t",
        audio_ref="tcf/audio/x.mp3",
        script="Question 1.\nFemme : Bonjour.\nQui parle ?",
        questions=[{"id": "x.q1", "prompt": "Qui parle ?", "options": list("abcd"), "answer": "a"}],
    )
    return ComprehensionSet(**{**base, **over})


def test_item_must_end_by_speaking_its_question():
    _item()
    with pytest.raises(ValidationError, match="speaking the question"):
        _item(script="Question 1.\nFemme : Bonjour.\nQui est là ?")


def test_item_is_exactly_one_question_with_a_difficulty():
    q = {"id": "x.q2", "prompt": "Qui parle ?", "options": list("abcd"), "answer": "b"}
    with pytest.raises(ValidationError, match="one question"):
        _item(questions=[*_item().model_dump()["questions"], q])
    with pytest.raises(ValidationError, match="one question"):
        _item(difficulty=None)


def test_tcf_mock_is_listening_only_and_lives_in_tcf(tmp_path):
    sec = {"skill": "speaking", "time_limit_seconds": 60, "speaking_prompts": ["p"]}
    with pytest.raises(ValidationError, match="listening"):
        ExamBlueprint(id="x", level="tcf", format="tcf", title="t", sections=[sec])
    (tmp_path / "a1" / "exam").mkdir(parents=True)
    (tmp_path / "a1" / "exam" / "x.yaml").write_text(
        "id: x\nlevel: a1\nformat: tcf\ntitle: t\nsections: [{skill: listening, "
        "time_limit_seconds: 60, comprehension_set_ids: [s]}]\n"
    )
    with pytest.raises(ExamError, match="tcf/exam"):
        load_blueprints(tmp_path, "a1")


# --- scoring --------------------------------------------------------------------


def test_tcf_points_span_100_to_699():
    assert tcf_points(0) == 100 and tcf_points(1) == 699 and tcf_points(2) == 699
    assert tcf_points(0.5) == 400


def test_listening_points_to_nclc_follow_the_recorded_table():
    for band, low in PATTERN["tests"]["listening"]["nclc"]["table"].items():
        assert nclc_from_tcf_listening(low) == band
        assert nclc_from_tcf_listening(low - 1) == band - 1
    assert nclc_from_tcf_listening(699) == 10


# --- taken in the exam: graded by the server ------------------------------------

_DB = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/tcf.db"
_engine = create_async_engine(_DB)
_Session = async_sessionmaker(_engine, expire_on_commit=False)


async def _setup():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with _Session() as s:
        await sync_sets(s, "tcf", SETS)
        await sync_blueprints(s, CONTENT_ROOT, "tcf")


asyncio.run(_setup())


async def _session():
    async with _Session() as s:
        yield s


class _U:
    id = 699


app = create_app()
app.dependency_overrides[get_session] = _session
app.dependency_overrides[get_current_user] = lambda: _U()
client = TestClient(app)


def test_listed_under_tcf_and_hides_answers_in_delivery():
    bps = client.get("/exam/blueprints?level=tcf").json()["blueprints"]
    assert bps == [{"id": BLUEPRINT.id, "title": BLUEPRINT.title, "format": "tcf", "sections": 1}]
    view = client.get(f"/comprehension/sets/{ITEMS[0].id}").json()
    assert "answer" not in str(view) and "script" not in view
    assert view["audio_url"] == f"/comprehension/audio/{ITEMS[0].id}"


def test_answers_are_graded_scored_and_reviewed():
    aid = client.post("/exam/start", json={"blueprint_id": BLUEPRINT.id}).json()["attempt_id"]
    # 30 right (the first 30), 1 wrong, 9 unanswered
    answers = {cs.questions[0].id: cs.questions[0].answer for cs in ITEMS[:30]}
    answers[ITEMS[30].questions[0].id] = next(
        o for o in ITEMS[30].questions[0].options if o != ITEMS[30].questions[0].answer
    )
    r = client.post(f"/exam/{aid}/answers", json={"skill": "listening", "answers": answers})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["correct"], body["total"]) == (30, 40)
    assert body["score"] == tcf_points(0.75) == 549 and body["clb"] == 10
    first, wrong, blank = body["results"][0], body["results"][30], body["results"][39]
    assert first["correct"] and first["script"].startswith("Question 1.")
    assert not wrong["correct"] and wrong["your_answer"]
    assert blank["your_answer"] is None and blank["correct_answer"] == ITEMS[39].questions[0].answer

    rep = client.post(f"/exam/{aid}/finish").json()["report"]
    assert rep["format"] == "tcf" and rep["points"] == {"listening": 549}
    assert rep["per_skill"] == {"listening": 10} and "TCF" in rep["note"]
    # finished: no regrading
    again = client.post(f"/exam/{aid}/answers", json={"skill": "listening", "answers": {}})
    assert again.status_code == 409


def test_answers_need_a_comprehension_section_of_the_mock():
    aid = client.post("/exam/start", json={"blueprint_id": BLUEPRINT.id}).json()["attempt_id"]
    r = client.post(f"/exam/{aid}/answers", json={"skill": "reading", "answers": {}})
    assert r.status_code == 422

"""LANGUAGE=es swaps the backend's language-specific values for the Spanish pack's:
prompts, STT/TTS language, voices, openers, exam framing, and the lexicon behind word
lookup (Spanish tables, never the French ones). French is the default and stays as it
was."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.ai.interfaces import LLMResult, Transcript, Usage
from app.api.deps import require_lexicon
from app.assessment.grader import WritingGrader
from app.config.settings import Settings
from app.content import conjugation, dictionary, lexicon
from app.content.enrich import GenderTable
from app.lang import PACKS, current_pack, read_prompt
from app.speech import examiner as ex
from app.speech.api import _translate_system
from app.speech.factory import build_tts
from app.speech.topics import SpeakingTopic, TopicOpener, framing
from app.tutor.orchestrator import Tutor

APP = Path(__file__).resolve().parents[1] / "app"


def _text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def test_french_is_the_default_pack_and_reads_the_prompt_files_in_place():
    assert current_pack().code == "fr"
    fr = APP / "tutor/prompts/a1_drill.md"
    assert read_prompt(fr) == _text(fr)
    assert Tutor(None, level="b2").system_prompt == _text(APP / "tutor/prompts/b2_drill.md")


def test_spanish_reads_the_es_prompt_siblings(spanish):
    assert Tutor(None, level="a1").system_prompt == _text(APP / "tutor/prompts/es/a1_drill.md")
    stage = ex.SpeakingExaminer(None, None, None)
    assert stage.system_prompt("conversation") == _text(APP / "speech/prompts/es/conversation.md")
    assert stage.system_prompt("nope") == _text(APP / "speech/prompts/es/examiner.md")
    assert WritingGrader(None)._system == _text(APP / "assessment/prompts/es/writing_grader.md")


def test_spanish_openers_directive_and_translation_speak_spanish(spanish):
    line = ex.canned_opener("examiner")
    assert "español" in line and ex.canned_opener_en(line).startswith("Hello!")
    assert "simple Spanish" in ex._opener_directive()
    assert "one line of Spanish" in _translate_system(current_pack().name)


def test_spanish_framing_names_the_dele_task_and_openers_take_es(spanish):
    topic = SpeakingTopic(id="es-t", level="a1", section="A", title="t", prompt="p")
    assert "DELE" in framing(topic) and "TEF" not in framing(topic)
    assert TopicOpener.model_validate({"es": "¡Hola!", "en": "Hi!"}).fr == "¡Hola!"


class _Recorder:
    """Stands in for STT, TTS and the LLM router; records the language asked for."""

    name = "fake"

    def __init__(self):
        self.langs = []

    def transcribe(self, *, audio, lang="fr"):
        self.langs.append(("stt", lang))
        return Transcript("hola", "fake")

    def synthesize(self, *, text, voice="", lang="fr"):
        self.langs.append(("tts", lang))
        return b"RIFF"

    def run(self, profile, **kw):
        return LLMResult("¿Y usted?", "fake", "fake", Usage())


def test_spanish_speaking_turn_transcribes_and_voices_spanish(spanish, monkeypatch):
    async def _zero(*a, **k):
        return 0

    monkeypatch.setattr(ex, "tokens_used_today", _zero)
    monkeypatch.setattr(ex, "add_usage", _zero)
    fake = _Recorder()
    stage = ex.SpeakingExaminer(fake, fake, fake)
    asyncio.run(stage.turn(None, 1, audio=b"x", daily_budget=10))
    assert fake.langs == [("stt", "es"), ("tts", "es")]


def test_spanish_whisper_warms_up_in_spanish(spanish, monkeypatch):
    from app.ai.adapters.faster_whisper_adapter import FasterWhisperAdapter

    warm = []

    class _Model:
        def __init__(self, *a, **k):
            pass

        def transcribe(self, audio, **kw):
            warm.append(kw["language"])
            return iter([]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=_Model))
    FasterWhisperAdapter(model="small")
    assert warm == ["es"]


def test_voices_default_to_the_pack(spanish, tmp_path):
    tts = build_tts(SimpleNamespace(tts_backend="piper", piper_voice=""))
    assert tts._voice == spanish.piper_voice
    assert Settings(piper_voice="s.onnx").word_voice == "s.onnx"  # es word voice not installed
    word = tmp_path / "w.onnx"
    word.touch()
    assert Settings(piper_word_voice=str(word)).word_voice == str(word)


def test_spanish_word_voice_is_sharvard():
    # bench/voices/README.md: sharvard is clearer than davefx on isolated words
    assert PACKS["es"].piper_word_voice == "/app/voices/es_ES-sharvard-medium.onnx"
    assert PACKS["es"].piper_voice == "/app/voices/es_ES-davefx-medium.onnx"


def test_french_word_voice_default_is_unchanged():
    assert Settings().piper_word_voice == ""
    assert PACKS["fr"].piper_word_voice == "/app/voices/fr_FR-siwis-medium.onnx"


def test_spanish_reads_its_own_lexicon_never_the_french_one(spanish):
    assert dictionary.entry("chien") is None and not lexicon.known("chien")
    assert dictionary.entry("perro")["en"] == "dog" and lexicon.known("perro")
    assert conjugation.present("manger") is None and conjugation.present("comer")
    assert GenderTable.load().get("casa") == "f" and GenderTable.load().get("chien") == ""
    require_lexicon()  # no raise: lookup is on


def test_a_pack_without_a_lexicon_degrades_lookup(monkeypatch):
    monkeypatch.setitem(PACKS, "fr", replace(PACKS["fr"], lexicon_dir=None))
    assert dictionary.entry("chien") is None and not lexicon.known("chien")
    assert conjugation.present("manger") is None
    assert len(GenderTable.load()) == 0
    with pytest.raises(HTTPException) as e:
        require_lexicon()
    assert e.value.status_code == 404


def test_french_lexicon_still_loads():
    assert dictionary.entry("chien") is not None and lexicon.known("chien")
    assert conjugation.present("manger") and len(GenderTable.load()) > 0
    require_lexicon()  # no raise


def test_pack_levels_come_from_the_content_tree():
    assert PACKS["fr"].levels == ["a1", "a2", "b1", "b2"]
    assert PACKS["fr"].cross_level_exams == ["tef"]


def test_spanish_vocab_review_strips_spanish_articles_and_names_no_french_word(spanish):
    """QA 1194/1196: el/los/las/una cards must normalise like the bare lemma."""
    from app.speech.vocab_review import _extract_system, _norm

    assert [_norm(w) for w in ("el abogado", "las abejas", "una alfombra")] == [
        "abogado",
        "abejas",
        "alfombra",
    ]
    assert "mot" not in _extract_system(spanish.name)


def test_french_vocab_review_still_strips_french_articles():
    from app.speech.vocab_review import _norm

    assert [_norm(w) for w in ("le chat", "de la bière", "l'été", "du pain")] == [
        "chat",
        "bière",
        "été",
        "pain",
    ]


def test_spanish_prompts_cover_tarea_a_roleplay_wrong_language_and_task_level(spanish):
    """QA 1195/1193/1253: prompt rules, es files only."""
    examiner = _text(APP / "speech/prompts/es/examiner.md")
    assert "answer their questions directly" in examiner and "usted" in examiner
    grader = _text(APP / "assessment/prompts/es/writing_grader.md")
    assert "Wrong language" in grader and "not in Spanish" in grader
    assert "target." not in grader and "B2 level" not in grader


def test_exam_note_names_the_packs_exam(spanish):
    from app.exam.clb import aggregate_report

    assert (
        aggregate_report({"reading": 5})["note"] == "Estimate only — not an official DELE result."
    )

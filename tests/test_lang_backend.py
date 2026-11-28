"""LANGUAGE=es swaps the backend's language-specific values for the Spanish pack's:
prompts, STT/TTS language, voices, openers, exam framing, and (no Spanish lexicon yet)
word lookup degrades to off. French is the default and stays as it was."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.ai.interfaces import LLMResult, Transcript, Usage
from app.api.deps import require_lexicon
from app.assessment.grader import WritingGrader
from app.config.settings import Settings, get_settings
from app.content import conjugation, dictionary, lexicon
from app.content.enrich import GenderTable
from app.lang import PACKS, current_pack, read_prompt
from app.speech import examiner as ex
from app.speech.api import _translate_system
from app.speech.factory import build_tts
from app.speech.topics import SpeakingTopic, TopicOpener, framing
from app.tutor.orchestrator import Tutor

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture
def spanish(monkeypatch):
    monkeypatch.setenv("LANGUAGE", "es")
    get_settings.cache_clear()
    yield PACKS["es"]
    monkeypatch.delenv("LANGUAGE")
    get_settings.cache_clear()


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


def test_french_word_voice_default_is_unchanged():
    assert Settings().piper_word_voice == ""
    assert PACKS["fr"].piper_word_voice == "/app/voices/fr_FR-siwis-medium.onnx"


def test_spanish_has_no_lexicon_so_lookup_degrades(spanish):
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

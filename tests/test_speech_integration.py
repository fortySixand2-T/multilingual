"""Real-adapter integration for the speech stack: faster-whisper (STT) + Piper (TTS).

Unlike test_speech.py (which fakes STT/TTS to test orchestration), this exercises
the *actual* models — the thing the self-host deploy stands up. The models are
heavy and absent in CI / local dev, so the whole module is skipped unless
RUN_SPEECH_INTEGRATION=1. They ARE baked into the self-host image (every pack's
voice: the image is shared), so run there; each check runs once per language in
SPEECH_LANGS (default "fr,es"). The image ships neither tests nor pytest, so copy
them in — on the Spanish instance, to keep the live French app untouched:

    bash scripts/run_speech_integration.sh   # from the Mac: a throwaway container

The STT half also runs on a Mac with faster-whisper + the cached `small` model (and
av==18.0.0, the locked version; av 19 breaks faster-whisper's decode):

    RUN_SPEECH_INTEGRATION=1 HF_HUB_OFFLINE=1 pytest tests/test_speech_integration.py \
      -k "whisper and not roundtrip"

Gating is explicit-opt-in (not auto-detect) so a stray run can never trigger a
multi-hundred-MB model download on an unsuspecting box.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path

import pytest

if os.getenv("RUN_SPEECH_INTEGRATION") != "1":
    pytest.skip(
        "real STT/TTS integration — set RUN_SPEECH_INTEGRATION=1 (needs whisper + piper)",
        allow_module_level=True,
    )

from app.ai.adapters.faster_whisper_adapter import FasterWhisperAdapter
from app.ai.adapters.piper_adapter import PiperAdapter

_FIXTURES = Path(__file__).resolve().parent.parent / "qa" / "fixtures" / "speech"
_VOICES = Path(os.getenv("PIPER_VOICES_DIR", "/app/voices"))
_WHISPER = os.getenv("WHISPER_MODEL", "small")


@dataclass(frozen=True)
class Lang:
    """One language pack's speech checks: its deployed Piper voice and fixtures."""

    voice: str
    hello: str  # clean fixture + words its transcript must contain (any one)
    hello_words: tuple[str, ...]
    phrase: str  # a short line to synthesize
    multiline: str  # an LLM-style reply spanning two lines
    roundtrip: str  # synthesized, then transcribed back: most words must survive
    graded: dict[str, str]  # fixture -> exact sentence; A1/A2 must transcribe ~verbatim
    webm: str | None = None  # a genuine Chrome MediaRecorder blob of `hello`


LANGS = {
    "fr": Lang(
        voice="fr_FR-upmc-medium.onnx",
        hello="hello-fr.wav",
        hello_words=("claire", "montréal", "montreal", "appelle"),
        phrase="Bonjour, je voudrais un café, s'il vous plaît.",
        multiline="Bonjour Claire.\nQu'est-ce qui t'a amenée à Montréal ?",
        roundtrip="Je voudrais réserver une table pour deux personnes.",
        graded={
            "graded-a1-fr.wav": "Je m'appelle Pierre et je suis venu ici pour apprendre l'anglais.",
            "graded-a2-fr.wav": "Je suis étudiant et j'ai besoin d'un logement à Paris.",
        },
        webm="hello-fr.webm",
    ),
    "es": Lang(
        voice="es_ES-davefx-medium.onnx",
        hello="hello-es.wav",
        hello_words=("lucía", "lucia", "sevilla", "llamo"),
        phrase="Hola, quisiera un café con leche, por favor.",
        multiline="Hola, Lucía.\n¿Qué te trajo a Sevilla?",
        roundtrip="¿Dónde está la estación de tren? Mañana salgo a las ocho.",
        graded={
            "graded-a1-es.wav": "Me llamo Pedro y trabajo en un banco.",
            "graded-a2-es.wav": "El fin de semana pasado fui a la playa con mis amigos.",
            "hello-es-mexico.wav": "Buenas tardes, quisiera reservar una mesa para cuatro "
            "personas el viernes.",
        },
    ),
}
# Every language whose voice is baked into this image (both are, in the shared image).
_CODES = [c for c in os.getenv("SPEECH_LANGS", "fr,es").split(",") if c]


def _words(text: str) -> list[str]:
    """Lowercased, accent- and punctuation-free words: what STT is scored on."""
    bare = unicodedata.normalize("NFKD", text.lower())
    bare = "".join(ch for ch in bare if not unicodedata.combining(ch))
    return re.findall(r"[a-zñ]+|\d+", bare.replace("'", " "))


def _recall(expected: str, got: str) -> float:
    """Share of the expected words the transcript contains."""
    want, have = _words(expected), set(_words(got))
    return sum(w in have for w in want) / len(want)


@pytest.fixture(scope="session", params=_CODES)
def lang(request) -> tuple[str, Lang]:
    return request.param, LANGS[request.param]


@pytest.fixture(scope="session")
def whisper() -> FasterWhisperAdapter:
    return FasterWhisperAdapter(model=_WHISPER, device="cpu", compute_type="int8")


@pytest.fixture(scope="session")
def piper(lang) -> PiperAdapter:
    # When integration is explicitly requested, a missing engine is a real failure,
    # not a skip — otherwise a broken deploy would look like a passing run.
    voice = _VOICES / lang[1].voice
    assert shutil.which("piper"), "piper binary not on PATH"
    assert voice.exists(), f"piper voice model missing: {voice}"
    return PiperAdapter(voice_model=str(voice))


def _wav_frames(b: bytes) -> int:
    with wave.open(io.BytesIO(b)) as w:
        return w.getnframes()


def test_piper_synthesizes_nonempty_wav(piper: PiperAdapter, lang) -> None:
    out = piper.synthesize(text=lang[1].phrase)
    assert out[:4] == b"RIFF", "output is not a WAV/RIFF container"
    assert _wav_frames(out) > 0, "synthesized WAV has no audio frames"


def test_whisper_transcribes_hello_fixture(whisper: FasterWhisperAdapter, lang) -> None:
    code, L = lang
    t = whisper.transcribe(audio=(_FIXTURES / L.hello).read_bytes(), lang=code)
    low = t.text.lower()
    assert any(w in low for w in L.hello_words), f"unexpected transcript: {t.text!r}"
    assert t.provider == "faster-whisper"


def test_whisper_transcribes_graded_fixtures_verbatim(whisper: FasterWhisperAdapter, lang) -> None:
    # A1/A2-length learner sentences must land nearly word for word with the deployed
    # small model (B1/B2 are known to slip — see qa/fixtures/speech/README.md).
    code, L = lang
    for name, sentence in L.graded.items():
        got = whisper.transcribe(audio=(_FIXTURES / name).read_bytes(), lang=code).text
        assert _recall(sentence, got) >= 0.85, f"{name}: {got!r}"


def test_piper_multiline_reply_is_a_single_wav(piper: PiperAdapter, lang) -> None:
    # An LLM reply spans multiple lines; Piper emits one WAV per line, so without
    # normalization a player cuts off at the first line break. The adapter must
    # collapse it to ONE wav (one RIFF header), not one-per-line.
    wav = piper.synthesize(text=lang[1].multiline)
    assert wav[:4] == b"RIFF"
    assert wav.count(b"RIFF") == 1, "multi-line reply produced multiple concatenated WAVs"
    assert _wav_frames(wav) > 0


def test_whisper_transcribes_browser_webm(whisper: FasterWhisperAdapter, lang) -> None:
    # hello-fr.webm is a genuine Chrome MediaRecorder webm/opus blob (same utterance
    # as hello-fr.wav), captured through the Speaking screen. This is the H1 path:
    # the real browser codec must decode (via PyAV) and transcribe, not just a clean
    # wav. The codec path is language-independent, so one language's blob covers it.
    code, L = lang
    if not L.webm:
        pytest.skip(f"no {code} webm fixture; the decode path is covered by another language")
    low = whisper.transcribe(audio=(_FIXTURES / L.webm).read_bytes(), lang=code).text.lower()
    assert any(w in low for w in L.hello_words), (
        f"browser webm/opus did not decode+transcribe: {low!r}"
    )


def test_whisper_rejects_non_audio(whisper: FasterWhisperAdapter, lang) -> None:
    # H9: corrupt / non-audio uploads must surface as TranscriptionError (→ 4xx),
    # not an opaque crash. empty.bin is 0 bytes; not-audio.bin is random bytes.
    from app.ai.errors import TranscriptionError

    for name in ("empty.bin", "not-audio.bin"):
        with pytest.raises(TranscriptionError):
            whisper.transcribe(audio=(_FIXTURES / name).read_bytes(), lang=lang[0])


def test_whisper_silence_is_empty_transcript(whisper: FasterWhisperAdapter, lang) -> None:
    # H9: silence must decode to an empty transcript so the turn is skipped, not billed.
    t = whisper.transcribe(audio=(_FIXTURES / "silence.wav").read_bytes(), lang=lang[0])
    assert t.text.strip() == "", f"silence produced a phantom transcript: {t.text!r}"


def test_piper_to_whisper_roundtrip(
    piper: PiperAdapter, whisper: FasterWhisperAdapter, lang
) -> None:
    # Synthesize known text, transcribe it back — proves both adapters interoperate
    # (incl. Piper's 22.05 kHz output decoding through whisper) without the LLM/HTTP,
    # and that the voice is intelligible (Spanish: ñ, ¿ and accents included).
    code, L = lang
    got = whisper.transcribe(audio=piper.synthesize(text=L.roundtrip), lang=code).text
    assert _recall(L.roundtrip, got) >= 0.8, f"roundtrip lost the content: {got!r}"

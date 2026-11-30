"""STT via faster-whisper (local). Vendor lib imported lazily, confined to adapters/.

Self-host path (plan §4.1): runs on CPU/GPU on the same box. The model is loaded
once at construction; transcription is a blocking call, so callers run it in a
worker thread.
"""

from __future__ import annotations

import io
import logging

from app.ai.interfaces import Transcript
from app.lang import current_pack

log = logging.getLogger(__name__)


class FasterWhisperAdapter:
    name = "faster-whisper"

    def __init__(
        self, *, model: str = "large-v3", device: str = "cpu", compute_type: str = "int8"
    ) -> None:
        from faster_whisper import WhisperModel  # lazy: heavy dep only when used

        try:
            self._model = WhisperModel(model, device=device, compute_type=compute_type)
            # One silent decode at boot: loads the CUDA kernels (cuBLAS/cuDNN) now, so a
            # missing library fails here and the first learner turn isn't the cold one.
            self._warm_up()
        except Exception as e:  # noqa: BLE001 — no GPU / CUDA libs: speaking must still work
            if device == "cpu":
                raise
            log.warning("whisper on %s failed (%s); falling back to CPU int8", device, e)
            device, compute_type = "cpu", "int8"
            self._model = WhisperModel(model, device=device, compute_type=compute_type)
        self.device = device
        log.info("whisper %s on %s (%s)", model, device, compute_type)

    def _warm_up(self) -> None:
        import numpy as np

        # vad_filter off, or the silence is stripped and nothing is actually decoded;
        # decoded in the pack's language, the one every learner turn will use
        segments, _ = self._model.transcribe(
            np.zeros(16000, dtype=np.float32), language=current_pack().code, vad_filter=False
        )
        list(segments)

    def transcribe(self, *, audio: bytes, lang: str = "fr") -> Transcript:
        from app.ai.errors import TranscriptionError

        # R1: lower the model's tendency to "fix" learner errors — no internal
        # language-model rescoring beyond default; we surface the raw transcript.
        try:
            # vad_filter: strip non-speech before decoding. Without it, Whisper
            # hallucinates phantom text on silence (e.g. "Sous-titres réalisés par
            # la communauté d'Amara.org"), which would bill a blank turn (H9).
            segments, _info = self._model.transcribe(
                io.BytesIO(audio), language=lang, vad_filter=True
            )
            # segments is a generator; decoding happens as it's consumed, so a
            # corrupt/non-audio upload raises here, not on the call above.
            text = " ".join(seg.text for seg in segments).strip()
        except Exception as e:  # noqa: BLE001 — any decode/inference failure is a bad upload
            raise TranscriptionError("could not decode the supplied audio") from e
        return Transcript(text=text, provider=self.name)

"""Spanish Piper voice comparison: synthesize fixed lines with each voice, transcribe
them back with faster-whisper `small` (the deployed STT), score word recall.

Usage: python compare_voices.py <voices_dir> <out_dir>

Needs `piper-tts` + `faster-whisper` + `av==18.0.0` (see README.md: on macOS, set
ESPEAK_DATA_PATH to a SHORT path to piper's bundled espeak-ng-data).
"""

import io
import json
import re
import sys
import time
import unicodedata
import wave
from pathlib import Path

from faster_whisper import WhisperModel
from piper import PiperVoice

LINES = [
    "Hola, me llamo Lucía y vivo en Sevilla.",
    "¿Dónde está la estación de tren? Mañana salgo a las ocho.",
    "Quisiera un café con leche y una tostada, por favor.",
    "El niño tiene cinco años y su hermana tiene doce.",
    "¡Qué día tan bonito! Vamos a la playa este fin de semana.",
    "Si hubiera sabido que llovía, habría traído el paraguas.",
    "Le recomiendo que reserve la habitación con antelación.",
    "Aunque el piso es pequeño, está muy bien situado.",
    "La reunión empieza a las nueve y media en la segunda planta.",
    "Me duele la cabeza desde ayer; creo que necesito ir al médico.",
    # isolated "My deck" words, said one per line
    "madrugada. ordenador. ayuntamiento. cumpleaños. jueves.",
    "lechuga. bolígrafo. señora. vacaciones. murciélago.",
]


def words(t: str) -> list[str]:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-z]+|\d+", t)


def recall(want: str, got: str) -> float:
    w, g = words(want), set(words(got))
    return sum(x in g for x in w) / len(w)


def main(voices_dir: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    stt = WhisperModel("small", device="cpu", compute_type="int8")
    report = {}
    for onnx in sorted(voices_dir.glob("*.onnx")):
        voice = PiperVoice.load(str(onnx))
        rows, synth_s, audio_s = [], 0.0, 0.0
        for i, line in enumerate(LINES):
            buf = io.BytesIO()
            t0 = time.perf_counter()
            with wave.open(buf, "wb") as w:
                voice.synthesize_wav(line, w)
            synth_s += time.perf_counter() - t0
            data = buf.getvalue()
            with wave.open(io.BytesIO(data)) as w:
                audio_s += w.getnframes() / w.getframerate()
            (out / f"{onnx.stem}-{i:02d}.wav").write_bytes(data)
            segs, _ = stt.transcribe(io.BytesIO(data), language="es", vad_filter=True)
            got = " ".join(s.text for s in segs).strip()
            rows.append({"line": line, "heard": got, "recall": round(recall(line, got), 3)})
        sent = [r["recall"] for r in rows[:-2]]
        report[onnx.stem] = {
            "sentence_recall": round(sum(sent) / len(sent), 3),
            "word_recall": round(sum(r["recall"] for r in rows[-2:]) / 2, 3),
            "rtf": round(synth_s / audio_s, 3),
            "rows": rows,
        }
        print(
            f"{onnx.stem:24} sentences {report[onnx.stem]['sentence_recall']:.3f}  "
            f"words {report[onnx.stem]['word_recall']:.3f}  rtf {report[onnx.stem]['rtf']:.3f}",
            flush=True,
        )
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

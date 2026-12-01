"""Isolated-word intelligibility: each word synthesized alone (as My deck plays it),
transcribed by faster-whisper small; exact-match rate per voice.
Usage: [BENCH_LANG=de] python word_voices.py <words.txt> <voice.onnx>...   (default: es)"""

import io
import json
import os
import re
import sys
import unicodedata
import wave
from pathlib import Path

from faster_whisper import WhisperModel
from piper import PiperVoice


def norm(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c)).replace("ß", "ss")
    return " ".join(re.findall(r"[a-z]+", t))


words = [line.strip() for line in open(sys.argv[1]) if line.strip()]
stt = WhisperModel("small", device="cpu", compute_type="int8")
out = {}
for v in sys.argv[2:]:
    voice = PiperVoice.load(v)
    misses = []
    for w in words:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as f:
            voice.synthesize_wav(w, f)
        segs, _ = stt.transcribe(
            io.BytesIO(buf.getvalue()), language=os.environ.get("BENCH_LANG", "es"), vad_filter=True
        )
        got = " ".join(s.text for s in segs)
        if norm(w).split()[-1] not in norm(got).split():
            misses.append((w, got.strip()))
    name = Path(v).stem
    out[name] = misses
    print(f"{name:24} {len(words) - len(misses)}/{len(words)}", flush=True)
json.dump(
    out, open(Path(sys.argv[1]).with_name("word_misses.json"), "w"), ensure_ascii=False, indent=1
)

#!/usr/bin/env python3
"""Generate TTS audio for content audio refs (text -> say -> mp3).

Audio is a *build artifact* regenerated from version-controlled text, so the text
stays the single source of truth:

  - vocab cards (`audio`)        <- the French word (`fr`)
  - listening comprehension      <- the set `script` (transcript)
  - lesson `listen_type` drills  <- the exercise `answer`
  - TCF listening items          <- the `script`, read by several voices (`synthesize_tcf`)

macOS only (uses `say`); encodes AIFF -> PCM WAV (built-in `afconvert`) -> MP3 (`lame`).
Idempotent: existing files are skipped unless `--force`.

    python scripts/gen_audio.py a1            # generate missing clips for level a1
    python scripts/gen_audio.py a1 --force    # regenerate all
    python scripts/gen_audio.py tcf           # the TCF mock's one-question items
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import yaml

CONTENT_ROOT = Path(__file__).resolve().parent.parent / "content"

# accent tag (ComprehensionSet.accent) -> installed macOS voice.
# Default is Québécois — the platform targets TEF Canada.
VOICE_BY_ACCENT = {"qc": "Amélie", "fr": "Jacques"}
DEFAULT_VOICE = "Amélie"


# A TCF item is read as on the exam: a narrator announces "Question N.", the document
# follows (each `Label : text` line in its speaker's voice, the label unspoken), then
# the narrator asks the question. Lower bands are read a little slower.
TCF = "tcf"  # job marker: build with synthesize_tcf
TCF_NARRATOR = "Thomas"
TCF_SPEAKERS = {
    "Femme": "Amélie",
    "Homme": "Jacques",
    "Femme 2": "Sandy (French (France))",
    "Homme 2": "Eddy (French (France))",
}
TCF_SLOW = ("a1", "a2")  # words per minute below the voices' default for these bands
RATE = 22050  # every installed French voice renders at 22.05 kHz mono


def tcf_lines(script: str) -> list[tuple[str, str]]:
    """(voice, text) per script line: first and last lines are the narrator's."""
    lines = [ln.strip() for ln in script.strip().splitlines() if ln.strip()]
    out = [(TCF_NARRATOR, lines[0])]
    for ln in lines[1:-1]:
        label, _, text = ln.partition(" : ")
        if label not in TCF_SPEAKERS:
            raise ValueError(f"TCF line without a known speaker label: {ln!r}")
        out.append((TCF_SPEAKERS[label], text))
    return [*out, (TCF_NARRATOR, lines[-1])]


def _voice(accent: str | None) -> str:
    return VOICE_BY_ACCENT.get(accent or "", DEFAULT_VOICE)


def _iter_yaml(d: Path):
    for f in sorted(d.glob("*.yaml")):
        yield yaml.safe_load(f.read_text())


def collect(level: str) -> list[tuple[str, str, str]]:
    """Return (filename, text, voice) jobs for every audio ref in the level."""
    root = CONTENT_ROOT / level
    jobs: list[tuple[str, str, str]] = []

    vdir = root / "vocab"
    if vdir.is_dir():
        for data in _iter_yaml(vdir):
            for card in data or []:
                # every vocab word gets a pronunciation clip, keyed by convention
                # `<level>/audio/<id>.mp3` (matches get_vocab in app/content/api.py)
                ref = card.get("audio") or f"{level}/audio/{card['id']}.mp3"
                jobs.append((Path(ref).name, card["fr"], DEFAULT_VOICE))
                # dual-gender words also get a feminine clip `<id>_f.mp3` from `fem`
                if card.get("gender") == "mf" and card.get("fem"):
                    jobs.append((f"{card['id']}_f.mp3", card["fem"], DEFAULT_VOICE))

    cdir = root / "comprehension"
    if cdir.is_dir():
        for data in _iter_yaml(cdir):
            if data and data.get("skill") == "listening" and data.get("audio_ref"):
                text = data.get("script") or data.get("title", "")
                tcf = data.get("exam") == "tcf"
                voice = f"{TCF}:{data['difficulty']}" if tcf else _voice(data.get("accent"))
                jobs.append((Path(data["audio_ref"]).name, text, voice))

    ldir = root / "lessons"
    if ldir.is_dir():
        for data in _iter_yaml(ldir):
            for ex in (data or {}).get("exercises", []):
                if ex.get("type") == "listen_type" and ex.get("audio_ref"):
                    jobs.append((Path(ex["audio_ref"]).name, ex["answer"], DEFAULT_VOICE))

    return jobs


def synthesize(text: str, voice: str, out: Path) -> None:
    with tempfile.TemporaryDirectory() as td:
        txt = Path(td) / "in.txt"
        aiff = Path(td) / "a.aiff"
        wav = Path(td) / "a.wav"
        txt.write_text(text)
        subprocess.run(["say", "-v", voice, "-f", str(txt), "-o", str(aiff)], check=True)
        subprocess.run(["afconvert", str(aiff), str(wav), "-d", "LEI16", "-f", "WAVE"], check=True)
        subprocess.run(["lame", "--quiet", "-V5", str(wav), str(out)], check=True)


def synthesize_tcf(script: str, difficulty: str, out: Path) -> None:
    """Join the item's lines, each in its voice, with exam-like pauses, into one mp3."""
    rate = ["-r", "155"] if difficulty in TCF_SLOW else []
    lines = tcf_lines(script)
    pause_after = [0.9] + [0.5] * (len(lines) - 3) + [1.2, 0.0]  # ..., before question, end
    with tempfile.TemporaryDirectory() as td:
        joined = Path(td) / "all.wav"
        with wave.open(str(joined), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"\0\0" * int(RATE * 0.5))  # a breath before "Question N."
            for i, ((voice, text), pause) in enumerate(zip(lines, pause_after, strict=True)):
                seg = Path(td) / f"{i}.wav"
                fmt = ["--file-format=WAVE", f"--data-format=LEI16@{RATE}"]
                subprocess.run(["say", "-v", voice, *rate, *fmt, "-o", str(seg), text], check=True)
                with wave.open(str(seg)) as r:
                    w.writeframes(r.readframes(r.getnframes()))
                w.writeframes(b"\0\0" * int(RATE * pause))
        subprocess.run(["lame", "--quiet", "-V5", str(joined), str(out)], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("level", nargs="?", default="a1")
    ap.add_argument("--force", action="store_true", help="regenerate files that exist")
    args = ap.parse_args()

    out_dir = CONTENT_ROOT / args.level / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = collect(args.level)
    if not jobs:
        print(f"no audio refs found for level {args.level!r}")
        return 0

    made = skipped = 0
    for name, text, voice in jobs:
        out = out_dir / name
        if out.exists() and not args.force:
            skipped += 1
            continue
        if not (text or "").strip():
            print(f"  ! {name}: empty text, skipping")
            continue
        if voice.startswith(f"{TCF}:"):
            synthesize_tcf(text, voice.split(":", 1)[1], out)
        else:
            synthesize(text, voice, out)
        made += 1
        print(f"  ♪ {name:24s} {voice:8s} <- {text[:48]!r}")

    print(f"level {args.level!r}: {made} generated, {skipped} already present")
    return 0


if __name__ == "__main__":
    sys.exit(main())

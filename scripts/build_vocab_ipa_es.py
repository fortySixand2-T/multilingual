#!/usr/bin/env python3
"""Fill `ipa` (and `fem_ipa`) on every Spanish vocab card, from the spelling.

French needs a lexicon (Lexique383) because its spelling is opaque; Spanish spelling
is regular enough that a rule-based transcriber is exact for the bank's words, so
there is no lexicon here — only a short EXCEPTIONS table for the few words that break
the rules (México with its old x, loanwords).

Notation — broad phonemic, Castilian (the bank's default accent and gen_audio's voice):
  - distinción: c(e,i) and z are /θ/, s is /s/
  - yeísmo: ll and consonantal y are both /ʝ/ (as the Mónica voice says them)
  - b/v are /b/, d /d/, g /g/: no [β ð ɣ] allophones; n stays n before b/p
  - r is the tap /ɾ/, the trill /r/ when written rr or after word start, n, l, s
  - j and g(e,i) are /x/, ñ /ɲ/, ch /tʃ/, x /ks/, h is silent
  - unstressed i/u next to another vowel are the glides /j w/ (bien, bueno, hoy)
  - stress: ˈ before the stressed syllable of every word of 2+ syllables (written
    accent, else the vowel/n/s rule); monosyllables and `para` stay unmarked
  - no slashes: the UI wraps the IPA in /…/, as it does for French

    python scripts/build_vocab_ipa_es.py            # print every spelling -> ipa
    python scripts/build_vocab_ipa_es.py --write    # write ipa into content-es YAML
"""

from __future__ import annotations

import argparse
import re
import sys
from itertools import pairwise
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a plain script

from app.lang import get_pack  # noqa: E402

CONTENT_ROOT = get_pack("es").content_root

# Words the spelling rules get wrong, as whole-word IPA.
EXCEPTIONS: dict[str, str] = {
    "méxico": "ˈmexiko",  # the old spelling keeps an x read as /x/
    "chef": "tʃef",
    "camping": "ˈkampin",
    "zoo": "ˈθoo",
    "pib": "peiˈbe",  # an acronym, spelled out letter by letter
    "software": "ˈsoftweɾ",  # English loanword
}

# Unstressed function words of 2+ syllables (monosyllables are never marked anyway).
UNSTRESSED = {"para"}

_ACCENTED = str.maketrans("áéíóú", "aeiou")
_VOWELS = set("aeiouáéíóú")
_ONSET_CLUSTERS = {(a, b) for a in "pbtdkgf" for b in ("ɾ", "l")} - {("d", "l")}


def _segments(word: str) -> list[tuple[str, bool]]:
    """Spelling -> [(phoneme, written-accent)]; vowels are single letters a e i o u."""
    w = word.lower()
    out: list[tuple[str, bool]] = []
    i = 0
    while i < len(w):
        c, nxt = w[i], w[i + 1 : i + 2]
        after = w[i + 2 : i + 3]
        if c in _VOWELS:
            out.append((c.translate(_ACCENTED), c in "áéíóú"))
        elif c == "ü":
            out.append(("u", False))
        elif c == "h":
            pass  # silent (ch is handled at c)
        elif c == "c":
            if nxt == "h":
                out.append(("tʃ", False))
                i += 1
            elif nxt in ("e", "i", "é", "í"):
                out.append(("θ", False))
            else:
                out.append(("k", False))
        elif c == "q":
            out.append(("k", False))
            if nxt == "u":
                i += 1  # qu: the u is silent
        elif c == "g":
            if nxt in ("e", "i", "é", "í"):
                out.append(("x", False))
            elif nxt == "u" and after in ("e", "i", "é", "í"):
                out.append(("g", False))
                i += 1  # gue/gui: the u is silent (güe keeps it, as ü)
            else:
                out.append(("g", False))
        elif c == "j":
            out.append(("x", False))
        elif c == "l" and nxt == "l":
            out.append(("ʝ", False))
            i += 1
        elif c == "y":
            # a consonant before a vowel (yo, playa); otherwise the vowel i (hoy, y)
            out.append(("ʝ", False) if nxt in _VOWELS else ("i", False))
        elif c == "r":
            if nxt == "r":
                out.append(("r", False))
                i += 1
            elif i == 0 or (out and out[-1][0] in ("n", "l", "s")):
                out.append(("r", False))
            else:
                out.append(("ɾ", False))
        elif c == "z":
            out.append(("θ", False))
        elif c == "v":
            out.append(("b", False))
        elif c == "ñ":
            out.append(("ɲ", False))
        elif c == "x":
            out += [("s", False)] if i == 0 else [("k", False), ("s", False)]
        elif c.isalpha():
            out.append((c, False))
        i += 1
    return out


def _syllables(segs: list[tuple[str, bool]]) -> tuple[list[str], int | None]:
    """Group segments into syllables; return (syllables, index of written stress)."""
    vowel = [p in "aeiou" for p, _ in segs]
    # An unaccented i/u next to another vowel is a glide; of two weak vowels
    # (ciudad, cuidado) the first one glides.
    glide = []
    for k, (p, acc) in enumerate(segs):
        prev = segs[k - 1] if k and vowel[k - 1] else None
        nxt = segs[k + 1] if k + 1 < len(segs) and vowel[k + 1] else None
        weak = vowel[k] and p in "iu" and not acc
        strong = [s for s in (prev, nxt) if s and (s[0] in "aeo" or s[1])]
        glide.append(weak and bool(strong or (nxt and nxt[0] in "iu")))
    # Each nucleus vowel owns the glides around it: one right after it (falling, hoy)
    # or, failing that, the ones before it (rising, bien).
    nuclei = [k for k in range(len(segs)) if vowel[k] and not glide[k]]
    if not nuclei:
        return ["".join(p for p, _ in segs)], None
    owner: list[int | None] = [k if k in nuclei else None for k in range(len(segs))]
    for k in range(len(segs)):
        if glide[k]:
            after = [n for n in nuclei if n > k]
            owner[k] = owner[k - 1] if k and owner[k - 1] is not None else after[0]
    starts = {n: min(k for k in range(len(segs)) if owner[k] == n) for n in nuclei}
    ends = {n: max(k for k in range(len(segs)) if owner[k] == n) + 1 for n in nuclei}
    bounds = [0]
    for a, b in pairwise(nuclei):
        cons = list(range(ends[a], starts[b]))  # the consonants between the two
        run = [segs[k][0] for k in cons]
        if not cons or len(run) == 1:
            cut = cons[0] if cons else starts[b]
        elif (run[-2], run[-1]) in _ONSET_CLUSTERS:
            cut = cons[-2]
        else:
            cut = cons[-1]
        bounds.append(cut)
    bounds.append(len(segs))
    spans = list(pairwise(bounds))
    sound = [{"i": "j", "u": "w"}[p] if glide[k] else p for k, (p, _) in enumerate(segs)]
    sylls = ["".join(sound[s:e]) for s, e in spans]
    written = next((n for n, (s, e) in enumerate(spans) if any(a for _, a in segs[s:e])), None)
    return sylls, written


def word_ipa(word: str) -> str:
    """One orthographic word -> IPA with its stress mark."""
    word = word.strip(".,;:!?¡¿()\"'").lower()
    if not word:
        return ""
    if word in EXCEPTIONS:
        return EXCEPTIONS[word]
    sylls, written = _syllables(_segments(word))
    if len(sylls) < 2 or word in UNSTRESSED:
        return "".join(sylls)
    if written is not None:
        stressed = written
    elif word[-1] in "aeiouns":
        stressed = len(sylls) - 2
    else:
        stressed = len(sylls) - 1
    return "".join(sylls[:stressed]) + "ˈ" + "".join(sylls[stressed:])


def ipa(text: str) -> str:
    """A headword or phrase -> IPA, word by word."""
    return " ".join(filter(None, (word_ipa(w) for w in re.split(r"[\s-]+", text))))


def bank() -> list[tuple[Path, dict]]:
    return [
        (f, card)
        for f in sorted(CONTENT_ROOT.glob("*/vocab/*.yaml"))
        for card in yaml.safe_load(f.read_text(encoding="utf-8")) or []
    ]


def _scalar(value: str) -> str:
    """The value as a YAML scalar, quoted only when it would not read back as itself
    (`no` is a boolean to YAML)."""
    return value if yaml.safe_load(f"k: {value}")["k"] == value else f'"{value}"'


def write() -> int:
    """Insert or replace `ipa:` after each card's `es:` line (`fem_ipa:` after `fem:`),
    keeping every file's own layout. Returns the number of files changed."""
    changed = 0
    for f in sorted({f for f, _ in bank()}):
        old = f.read_text(encoding="utf-8")
        out = []
        for ln in old.splitlines():
            if re.match(r"\s+(fem_)?ipa:", ln):
                continue
            out.append(ln)
            if m := re.match(r"(\s+)(es|fem):\s*(.+)$", ln):
                field = "ipa" if m.group(2) == "es" else "fem_ipa"
                spelled = yaml.safe_load(m.group(3))
                out.append(f"{m.group(1)}{field}: {_scalar(ipa(str(spelled)))}")
        text = "\n".join(out) + "\n"
        if text != old:
            f.write_text(text, encoding="utf-8")
            changed += 1
    return changed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true", help="write ipa into the YAML")
    args = ap.parse_args()
    if args.write:
        print(f"wrote {write()} files", file=sys.stderr)
        return
    for _, card in bank():
        for field in ("es", "fem"):
            if card.get(field):
                print(f"{card[field]}\t{ipa(card[field])}")


if __name__ == "__main__":
    main()

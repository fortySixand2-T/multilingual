#!/usr/bin/env python3
"""Similarity gate between the French app and its twins (Spanish, German, …).

Every other language is the French skeleton with different data. This checks it
stays that way, so they can later merge into one app with a language option.
A pack is gated once it has a level (a path.yaml); an empty scaffold is not.

  1. layout    every twin level uses only the layout French already has
               (no language-only directories or file kinds), and every French
               prompt file has the twin's sibling (prompts/<code>/<same name>)
  2. schema    every twin file loads through the same models and loaders
  3. drift     no code outside app/lang/ branches on a language code — the pack's
               fields are the only switch
  4. report    per-level counts, twin vs French (information, not a gate)

    python scripts/check_parity.py          # gates + parity table
    python scripts/check_parity.py --quiet  # gates only

`tests/test_parity.py` runs the gates in CI.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from app.assessment.loader import load_tasks
from app.comprehension.loader import load_sets
from app.content.loader import load_content
from app.exam.loader import load_blueprints
from app.lang import PACKS, REPO_ROOT
from app.speech.topics import load_topics

FR = PACKS["fr"]
# The packs gated against French: every other pack that has authored a level.
TWINS = [p for c, p in sorted(PACKS.items()) if c != "fr" and p.levels]

# What a level holds, and how to count it. The loaders double as the schema gate.
SECTIONS = {
    "vocab": lambda root, lvl: load_content(root, lvl).vocab,
    "lessons": lambda root, lvl: load_content(root, lvl).lessons,
    "comprehension": load_sets,
    "speaking": load_topics,
    "writing": load_tasks,
    "exam": load_blueprints,
}

# A comparison of the language setting / a pack's code against a literal code.
_CODES = "|".join(sorted(PACKS))
_DRIFT = re.compile(rf"""(language|lang|\.code)\s*[!=]=\s*["']({_CODES})["']""")
_DRIFT_SCAN = ("app", "scripts", "web/src")
_DRIFT_ALLOWED = ("app/lang/",)


def levels(root: Path) -> list[str]:
    return sorted(p.parent.name for p in root.glob("*/path.yaml"))


def layout(level_dir: Path) -> set[str]:
    """Relative dirs plus the file suffixes in each: the shape, not the data."""
    shape = set()
    for p in level_dir.rglob("*"):
        rel = p.relative_to(level_dir)
        shape.add(f"{rel}/" if p.is_dir() else f"{rel.parent}/*{p.suffix}")
    return shape


def check_layout() -> list[str]:
    failures = []
    for twin in TWINS:
        for lvl in levels(twin.content_root):
            fr_dir = FR.content_root / lvl
            if not fr_dir.is_dir():
                failures.append(f"layout: {twin.content_dir}/{lvl} has no French counterpart")
                continue
            extra = layout(twin.content_root / lvl) - layout(fr_dir)
            failures += [
                f"layout: {twin.content_dir}/{lvl}/{x} is not in the French layout"
                for x in sorted(extra)
            ]
    return failures


def french_prompts() -> list[Path]:
    """The French LLM prompts (app/**/prompts/*.md), which every twin mirrors."""
    return sorted((REPO_ROOT / "app").glob("*/prompts/*.md"))


def check_prompts() -> list[str]:
    """Every French LLM prompt has each twin pack's version."""
    return [
        f"prompts: {rel(fr)} has no {twin.name} sibling {rel(twin.prompt_path(fr))}"
        for twin in TWINS
        for fr in french_prompts()
        if not twin.prompt_path(fr).is_file()
    ]


def rel(p: Path) -> str:
    return p.relative_to(REPO_ROOT).as_posix()


def counts(root: Path, lvl: str) -> tuple[dict[str, int], list[str]]:
    out, failures = {}, []
    for name, load in SECTIONS.items():
        try:
            out[name] = len(load(root, lvl))
        except Exception as exc:  # noqa: BLE001 - any load failure is a schema failure
            out[name] = 0
            failures.append(
                f"schema: {root.name}/{lvl}/{name} does not load — {str(exc).splitlines()[0]}"
            )
    return out, failures


def check_drift() -> list[str]:
    failures = []
    for top in _DRIFT_SCAN:
        for f in (REPO_ROOT / top).rglob("*"):
            rel = f.relative_to(REPO_ROOT).as_posix()
            if f.suffix not in {".py", ".ts", ".tsx"} or rel.startswith(_DRIFT_ALLOWED):
                continue
            if "node_modules" in rel or ".test." in rel or rel == "scripts/check_parity.py":
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if _DRIFT.search(line):
                    failures.append(
                        f"drift: {rel}:{n} branches on a language code — use a pack field"
                    )
    return failures


def main(argv: list[str]) -> int:
    failures = check_layout() + check_prompts() + check_drift()
    french = {lvl: counts(FR.content_root, lvl)[0] for lvl in levels(FR.content_root)}
    for twin in TWINS:
        rows = []
        for lvl, fr in french.items():
            if (twin.content_root / lvl / "path.yaml").is_file():
                got, errs = counts(twin.content_root, lvl)
                failures += errs
            else:
                got = dict.fromkeys(SECTIONS, 0)
            rows.append((lvl, fr, got))
        if "--quiet" not in argv:
            print(f"{'level':<6}" + "".join(f"{s:>16}" for s in SECTIONS))
            for lvl, fr, got in rows:
                print(f"{lvl:<6}" + "".join(f"{f'{got[s]}/{fr[s]}':>16}" for s in SECTIONS))
            print(f"({twin.name}/French)\n")
    for f in failures:
        print(f"  - {f}")
    print("parity OK" if not failures else f"{len(failures)} parity problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

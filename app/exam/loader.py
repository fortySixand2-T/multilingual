"""Load + validate exam blueprints.

Per-level mocks live in content/<level>/exam/*.yaml: DELF mocks (`format: delf`) and
the older TEF-style level practice mocks (default format).
The TEF Canada and TCF Canada exams are not per level — each spans every difficulty in
one sitting — so their mocks live in an exam-only dir named after the format
(content/tef/, content/tcf/) and may reference content from every level, plus the
dir's own exam-only sets (content/tcf/comprehension/: the one-question TCF items).
"""

from __future__ import annotations

from pathlib import Path

from app.assessment.loader import load_tasks
from app.comprehension.loader import load_sets
from app.exam.models import ExamBlueprint
from app.loaders import load_keyed_yaml

CROSS_LEVEL = ("tef", "tcf")  # exam-only dirs; a mock there must be of that format


class ExamError(Exception):
    pass


def content_levels(content_root: str | Path) -> list[str]:
    """The CEFR levels with authored content (same rule as the content checker)."""
    return sorted(p.parent.name for p in Path(content_root).glob("*/path.yaml"))


def load_blueprints(content_root: str | Path, level: str) -> dict[str, ExamBlueprint]:
    bps = load_keyed_yaml(
        Path(content_root) / level / "exam",
        ExamBlueprint,
        duplicate_error=lambda i, f: ExamError(f"duplicate exam blueprint id {i!r} ({f})"),
    )
    for bp in bps.values():
        home = bp.format if bp.format in CROSS_LEVEL else "<level>"
        # (per-level practice mocks default to the TEF format, so only TCF is barred there)
        misplaced = bp.format != level if level in CROSS_LEVEL else bp.format == "tcf"
        if misplaced:
            kind = "cross-level" if home != "<level>" else "per level"
            raise ExamError(
                f"{bp.id}: {bp.format.upper()} mocks are {kind} — move it to {home}/exam"
            )
    _check_references(bps, content_root, level)
    return bps


def _check_references(bps: dict[str, ExamBlueprint], content_root: str | Path, level: str) -> None:
    """A mock only references content other modules own. Resolve every reference
    against *this level's* content (every level's and its own, for TEF/TCF) so a
    typo'd id (or a cross-level one in a per-level mock) fails the load instead of
    500ing at exam time."""
    levels = [*content_levels(content_root), level] if level in CROSS_LEVEL else [level]
    sets = {k: v for lvl in levels for k, v in load_sets(content_root, lvl).items()}
    task_ids = {t for lvl in levels for t in load_tasks(content_root, lvl)}
    errors: list[str] = []

    for bp in bps.values():
        for sec in bp.sections:
            for sid in sec.comprehension_set_ids:
                cs = sets.get(sid)
                if cs is None:
                    errors.append(
                        f"{bp.id}: {sec.skill} section references comprehension set "
                        f"{sid!r} not in level {level!r}"
                    )
                elif cs.skill != sec.skill:
                    errors.append(
                        f"{bp.id}: {sec.skill} section references {sid!r}, "
                        f"which is a {cs.skill} set"
                    )
            for tid in sec.writing_task_ids:
                if tid not in task_ids:
                    errors.append(
                        f"{bp.id}: writing section references task {tid!r} not in level {level!r}"
                    )

    if errors:
        raise ExamError("exam blueprint reference errors:\n  - " + "\n  - ".join(errors))

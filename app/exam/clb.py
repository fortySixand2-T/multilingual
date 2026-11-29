"""Mock scoring: TEF → CLB bands, diplomas (DELF, DELE) → points /25 per section.

Output is an estimate, never an official score (R3).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.lang import current_pack

# comprehension score fraction -> CLB band (approximate; calibrate against real data later)
_BANDS: list[tuple[float, int]] = [
    (0.90, 9),
    (0.80, 8),
    (0.70, 7),
    (0.55, 6),
    (0.40, 5),
    (0.25, 4),
    (0.00, 3),
]


def clb_from_fraction(fraction: float) -> int:
    frac = max(0.0, min(1.0, fraction))
    for threshold, band in _BANDS:
        if frac >= threshold:
            return band
    return 3


def aggregate_report(per_skill: dict[str, int]) -> dict:
    """Build the CLB report from per-skill bands. Overall = the floor across skills
    (a profile is only as strong as its weakest skill, like CLB reporting)."""
    bands = [b for b in per_skill.values() if b is not None]
    overall = min(bands) if bands else None
    return {
        "per_skill": per_skill,
        "overall": overall,
        "target_met": overall is not None and overall >= 7,  # CLB 7 goal
        "note": f"Estimate only — not an official {current_pack().ui['exam']} result.",
    }


# Diplomas: a per-level exam of four sections, each marked /25 (total /100). They
# share the points machinery and differ only in their pass rule.
SECTION_MAX = 25


@dataclass(frozen=True)
class PassRule:
    name: str  # the diploma, as the learner sees it
    pass_total: float  # minimum total /100
    section_min: float = 0  # minimum in every section
    # Skill groups that must each reach `group_min` points (DELE is assessed in groups).
    groups: tuple[tuple[str, ...], ...] = ()
    group_min: float = 0

    def passed(self, per_skill: dict[str, float]) -> bool:
        return (
            sum(per_skill.values()) >= self.pass_total
            and all(v >= self.section_min for v in per_skill.values())
            and all(sum(per_skill.get(s, 0) for s in g) >= self.group_min for g in self.groups)
        )


DIPLOMAS: dict[str, PassRule] = {
    # DELF: 50/100 overall AND at least 5/25 in each section (a single very weak
    # skill fails the whole exam).
    "delf": PassRule("DELF", pass_total=50, section_min=5),
    # DELE (Instituto Cervantes): 60/100, assessed in two groups that must each reach
    # 30/50 — reading + writing, and listening + speaking. A strong group can't carry
    # a weak one; there is no per-section floor.
    "dele": PassRule(
        "DELE",
        pass_total=60,
        groups=(("reading", "writing"), ("listening", "speaking")),
        group_min=30,
    ),
}


def half_point(points: float) -> float:
    """Round to the nearest half point, halves up (the grids' granularity; round() is banker's)."""
    return math.floor(points * 2 + 0.5) / 2


def diploma_points(fraction: float) -> float:
    """Comprehension score fraction -> diploma points /25."""
    return half_point(max(0.0, min(1.0, fraction)) * SECTION_MAX)


def band_from_points(points: float) -> int:
    """Diploma points /25 -> the 1-12 band the Readiness card tracks (15/25, the usual
    diploma pass mark, lands on the band-7 goal)."""
    return max(1, round(points / SECTION_MAX * 12))


def diploma_report(fmt: str, per_skill: dict[str, float]) -> dict:
    rule = DIPLOMAS[fmt]
    return {
        "format": fmt,
        "per_skill": per_skill,
        "total": sum(per_skill.values()),
        "max": SECTION_MAX * len(per_skill),
        "passed": rule.passed(per_skill),
        "note": f"Estimate only — not an official {rule.name} result.",
    }

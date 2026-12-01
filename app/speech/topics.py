"""Speaking topics: authored TEF Expression Orale prompts the learner picks to
frame a practice session.

`SpeakingTopic` is authored content (content/<level>/speaking/*.yaml). Topics are
synced into `speaking_topics` per level (delete-and-replace), then listed by the
API and used to seed the examiner's system prompt for a focused session.

Section A = obtain information (the learner asks the examiner questions);
Section B = give and defend an opinion (the learner develops an argument).
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.lang import PACKS, current_pack
from app.loaders import load_keyed_yaml
from app.speech.tables import SpeakingTopicRow

DEFAULT_CONTENT_ROOT = current_pack().content_dir


class TopicError(Exception):
    pass


class TopicOpener(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Plain TTS-safe target-language line: one greeting/role line + one question.
    # Spelled by pack code (`fr:`, `es:`, `de:`) in YAML, like Vocab's word field.
    fr: str = Field(validation_alias=AliasChoices(*PACKS))
    en: str  # authored subtitle, so the opener never needs a translation call


class SpeakingTopic(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    level: str
    # "A"/"B" are the two TEF Expression Orale sections. "C" is an everyday
    # conversation — not an exam task at all: at A1 a learner needs to chat about
    # their family or order a coffee long before they can argue a position.
    section: Literal["A", "B", "C"]
    title: str
    prompt: str  # the French task statement shown to the learner
    # Angles the learner can develop — shown as hints and blended into the
    # examiner framing so follow-ups push toward these.
    points: list[str] = []
    # English support for the lower levels: a beginner cannot read a French hint
    # about what to say next. Optional — b1/b2 stay French-only on purpose.
    prompt_en: str = ""
    points_en: list[str] = []
    # Authored opening lines. When present, the session opens with one picked at
    # random (pre-voiced, no LLM call: ~0.1 s instead of ~2 s); several variants keep
    # repeat sessions from feeling canned. Absent -> the LLM writes the opener.
    openers: list[TopicOpener] = []


def load_topics(content_root: str | Path, level: str) -> dict[str, SpeakingTopic]:
    return load_keyed_yaml(
        Path(content_root) / level / "speaking",
        SpeakingTopic,
        duplicate_error=lambda i, f: TopicError(f"duplicate speaking topic id {i!r} ({f})"),
    )


def framing(topic: SpeakingTopic) -> str:
    """A system-prompt addendum that focuses the examiner on this topic. Composed
    from the section so Section A (get info) and Section B (argue) are role-played
    correctly."""
    points = ", ".join(topic.points)
    hint = f" Encourage them to cover: {points}." if points else ""
    if topic.section == "C":
        return (
            "\n\n## Today's conversation\n"
            f"You and the learner are having an everyday conversation: «{topic.prompt}». "
            "This is NOT an exam task — be a warm, patient conversation partner, not an "
            "examiner. YOU open and keep it going: ask one short, simple question at a "
            "time, react to what they say before asking the next one, and keep your own "
            "turns to one or two short sentences. If they stall or go quiet, offer them "
            "two simple options to choose between rather than repeating the question."
            f"{hint}"
        )
    if topic.section == "A":
        return (
            f"\n\n## Today's task ({current_pack().speaking_sections['A']})\n"
            f"The learner is practising this task: «{topic.prompt}». Play the relevant role and "
            "let THEM lead by asking you questions to get the information they need. Stay in "
            "that role for the whole conversation: answer each question they ask directly, in "
            "role, with concrete invented details (prices, times, places). Do not comment on "
            "their question or ask them to ask more. Only if their turn contains no question at "
            "all, suggest one thing they could ask next."
            f"{hint}"
        )
    return (
        f"\n\n## Today's task ({current_pack().speaking_sections['B']})\n"
        f"The learner is practising this task: «{topic.prompt}». Keep the conversation on this "
        "topic and help them build and structure an argument: acknowledge their point, then ask "
        "one follow-up that pushes them to develop or justify it further."
        f"{hint}"
    )


async def sync_topics(session: AsyncSession, content_root: str | Path, level: str) -> int:
    topics = load_topics(content_root, level)
    await session.execute(delete(SpeakingTopicRow).where(SpeakingTopicRow.level == level))
    for t in topics.values():
        session.add(
            SpeakingTopicRow(
                id=t.id, level=level, section=t.section, data=t.model_dump(mode="json")
            )
        )
    await session.commit()
    return len(topics)


async def _main(level: str, content_root: str) -> None:
    from app.db.session import SessionLocal

    async with SessionLocal() as session:
        n = await sync_topics(session, content_root, level)
    print(f"synced level {level!r}: {n} speaking topics")


if __name__ == "__main__":
    _level = sys.argv[1] if len(sys.argv) > 1 else "a1"
    _root = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_CONTENT_ROOT
    asyncio.run(_main(_level, _root))

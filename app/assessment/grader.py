"""Writing grader: routes through the `writing_feedback` profile, parses the
strict-JSON result, validates it, and enforces a daily budget.

Robustness for R3: low temperature + few-shot-anchored prompt (in the prompt
file) keep scores stable; strict parse + Pydantic validation reject a malformed
grade instead of silently trusting it.
"""

from __future__ import annotations

import functools
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.interfaces import Msg
from app.assessment.models import CriterionScore, WritingFeedback
from app.content import lexicon
from app.lang import current_pack, read_prompt
from app.usage.service import add_usage, tokens_used_today

_PROMPT = Path(__file__).parent / "prompts" / "writing_grader.md"
_PROFILE = "writing_feedback"
_FEATURE = "writing_feedback"

# Below this share of lexicon words a submission is another language (QA 1280). Measured:
# misspelled learner Spanish 0.67-1.0, French 0.23-0.41 (it shares de/que/pour…), English
# ~0.3; Italian/Portuguese ~0.53 still reach the grader. Too short to tell: graded.
_MIN_KNOWN_SHARE = 0.5
_MIN_WORDS_TO_TELL = 5

OVER_BUDGET_MESSAGE = "You've reached today's writing-feedback limit. Try again tomorrow."


class GradingError(Exception):
    """The model's response could not be parsed/validated as feedback."""


@dataclass(frozen=True)
class GradeResult:
    over_budget: bool
    feedback: WritingFeedback | None
    provider: str
    model: str
    tokens_used_today: int
    daily_budget: int
    word_count: int


def extract_json(text: str) -> dict:
    """Pull a JSON object out of the model's reply (tolerates code fences/prose)."""
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    blob = fenced.group(1) if fenced else None
    if blob is None:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise GradingError("no JSON object found in model response")
        blob = text[start : end + 1]
    try:
        return json.loads(blob)
    except json.JSONDecodeError as e:
        raise GradingError(f"invalid JSON from model: {e}") from e


# The curated grammar points the prompt lets a correction cite (R4).
GRAMMAR_REFERENCES = {
    "accord-sujet-verbe",
    "accord-genre-nombre",
    "temps-passe",
    "prepositions",
    "pronoms",
    "ordre-des-mots",
    "orthographe",
    "elision",
    "choix-lexical",
}


def _is_genuine(c) -> bool:
    """Measured on the box's 7B model: real errors come back citing a curated rule,
    while the "corrections" it invents on correct French (synonyms, rephrasings,
    "adaptées à" -> "pour") almost all cite none. So no rule, no correction."""
    return c.reference in GRAMMAR_REFERENCES and c.correction.strip() != c.excerpt.strip()


def parse_feedback(text: str) -> WritingFeedback:
    data = extract_json(text)
    # one malformed correction (no excerpt) shouldn't fail the whole grade
    raw = data.get("corrections")
    if isinstance(raw, list):
        data["corrections"] = [
            c for c in raw if isinstance(c, dict) and c.get("excerpt") and c.get("correction")
        ]
    fb = WritingFeedback.model_validate(data)
    fb.corrections = [c for c in fb.corrections if _is_genuine(c)]
    return fb


def _wrong_language_feedback() -> WritingFeedback:
    """Band 1 and zero scores, as the grader prompt asks for text in the wrong language."""
    name = current_pack().name
    return WritingFeedback(
        clb_estimate=1,
        criteria=[
            CriterionScore(name=n, score=0)
            for n in ("task_fulfillment", "coherence", "vocabulary", "grammar")
        ],
        corrections=[],
        overall=f"This response is not in {name}. Rewrite it in {name} to get feedback.",
    )


class WritingGrader:
    def __init__(self, router) -> None:
        self._router = router
        self._system = read_prompt(_PROMPT)

    def build_messages(
        self,
        *,
        task_prompt: str,
        section: str,
        submission: str,
        target_vocab_fr: list[str] | None = None,
    ) -> tuple[str, list[Msg]]:
        target_line = ""
        if target_vocab_fr:
            words = ", ".join(target_vocab_fr)
            target_line = (
                f"Target vocabulary (in-level words the task nudges the learner to use): "
                f"{words}\n"
                "Reward appropriate use of these under `vocabulary`, and note in `overall` "
                "which were used well or missed — but do not penalise omissions.\n"
            )
        user = (
            f"Section: {section}\n"
            f"Task: {task_prompt}\n"
            f"{target_line}\n"
            f'Learner\'s submission:\n"""\n{submission}\n"""\n\n'
            "Grade it and return only the JSON object."
        )
        return self._system, [Msg("user", user)]

    def grade_text(
        self,
        *,
        task_prompt: str,
        section: str,
        submission: str,
        target_vocab_fr: list[str] | None = None,
    ):
        """Build the prompt, call the router, parse the feedback. Sync — shared by
        the async budgeted `grade()` and the calibration CLI. Returns
        (WritingFeedback, LLMResult); raises GradingError on unparseable output."""
        system, messages = self.build_messages(
            task_prompt=task_prompt,
            section=section,
            submission=submission,
            target_vocab_fr=target_vocab_fr,
        )
        result = self._router.run(
            _PROFILE, system=system, messages=messages, temperature=0.1, max_tokens=1500
        )
        return parse_feedback(result.text), result

    async def grade(
        self,
        session: AsyncSession,
        user_id: int,
        *,
        task_prompt: str,
        section: str,
        submission: str,
        daily_budget: int,
        target_vocab_fr: list[str] | None = None,
        today: date | None = None,
    ) -> GradeResult:
        today = today or date.today()
        word_count = len(submission.split())
        used = await tokens_used_today(session, user_id, _FEATURE, today)
        if used >= daily_budget:
            return GradeResult(True, None, "", "", used, daily_budget, word_count)

        if (
            current_pack().lexis.require_known_word
            and word_count >= _MIN_WORDS_TO_TELL
            and lexicon.known_share(submission) < _MIN_KNOWN_SHARE
        ):  # decided by the lexicon, not the model, which ignores the prompt rule
            return GradeResult(
                False,
                _wrong_language_feedback(),
                "rules",
                "language-check",
                used,
                daily_budget,
                word_count,
            )

        feedback, result = await anyio.to_thread.run_sync(
            functools.partial(
                self.grade_text,
                task_prompt=task_prompt,
                section=section,
                submission=submission,
                target_vocab_fr=target_vocab_fr,
            )
        )
        spent = result.usage.input_tokens + result.usage.output_tokens
        await add_usage(
            session, user_id, _FEATURE, result.usage.input_tokens, result.usage.output_tokens, today
        )
        return GradeResult(
            False, feedback, result.provider, result.model, used + spent, daily_budget, word_count
        )

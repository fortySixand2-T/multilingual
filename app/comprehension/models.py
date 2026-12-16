"""Comprehension content schema (reading + listening MCQ sets).

A set is a passage (reading) or an audio clip (listening) with MCQ questions, each
carrying its own explanation (shown after grading). Listening sets are accent-
tagged (R6) and carry a no-replay flag for exam-style practice.

A TCF set (`exam: tcf`) follows the TCF reading paper instead of the TEF: short
documents on one `topic` (a notice, an email, an article), one question each, four
choices. Its `vocab` (bank word ids, any level, each one used in the documents) makes the
topic's flash-card deck.

A TCF listening item (`exam: tcf`, `skill: listening`) is one recording with one
question, as on the TCF listening paper: the `script` is read as
"Question N." -> the document -> the question, so the question is heard, not read,
and only the four choices are on screen. Its `difficulty` (CEFR band) places it on the
paper's A1 -> C2 climb. See docs/exam-patterns/tcf-canada.yaml.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

_Strict = ConfigDict(extra="forbid")


class ComprehensionQuestion(BaseModel):
    model_config = _Strict
    id: str
    prompt: str
    options: list[str]
    answer: str
    explain: str = ""

    @model_validator(mode="after")
    def _answer_in_options(self) -> "ComprehensionQuestion":
        if self.answer not in self.options:
            raise ValueError(f"{self.id}: answer {self.answer!r} not in options")
        return self


class ComprehensionSet(BaseModel):
    model_config = _Strict
    id: str
    level: str
    skill: Literal["reading", "listening"]
    title: str
    time_limit_seconds: int | None = None  # timed sets (None = untimed)
    passage: str | None = None  # reading
    audio_ref: str | None = None  # listening — storage key
    script: str | None = None  # listening transcript: TTS source + post-grading review
    accent: str | None = None  # e.g. "qc", "fr" — accent-tagged library
    allow_replay: bool = True  # False = no-replay (exam mode)
    pass_threshold: float = 0.6
    exam: Literal["tef", "tcf"] = "tef"
    topic: str | None = None  # a TCF set's theme: logement, travail, …
    vocab: list[str] = []  # a TCF set's deck: bank word ids
    difficulty: Literal["a1", "a2", "b1", "b2", "c1", "c2"] | None = None  # TCF item band
    questions: list[ComprehensionQuestion]

    @model_validator(mode="after")
    def _skill_requirements(self) -> "ComprehensionSet":
        if not self.questions:
            raise ValueError(f"{self.id}: needs at least one question")
        if self.skill == "reading" and not self.passage:
            raise ValueError(f"{self.id}: reading set requires a passage")
        if self.skill == "listening" and not self.audio_ref:
            raise ValueError(f"{self.id}: listening set requires an audio_ref")
        tcf_listening = self.exam == "tcf" and self.skill == "listening"
        if self.exam == "tcf" and not tcf_listening and not (self.topic and self.vocab):
            raise ValueError(f"{self.id}: a TCF set needs a topic and its vocab")
        if tcf_listening:
            if len(self.questions) != 1 or not self.difficulty or not self.script:
                raise ValueError(
                    f"{self.id}: a TCF listening item is one question, a difficulty and a script"
                )
            if not self.script.rstrip().endswith(self.questions[0].prompt):
                raise ValueError(f"{self.id}: the script must end by speaking the question")
        if self.exam == "tcf" and any(len(q.options) != 4 for q in self.questions):
            raise ValueError(f"{self.id}: TCF questions have four choices")
        return self

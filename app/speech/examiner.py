"""Speaking loop: transcribe → examiner role-play → (optional) TTS reply.

Honors the speech risks:
- R1: the raw transcript is returned to the caller (shown to the learner).
- R2: the prompt judges content/range/coherence/fluency only — never pronunciation
  (the model sees text, not audio).
- R10: raw audio is never persisted; only the transcript + reply are stored.

Blocking STT/TTS/LLM calls run in a worker thread (plan §4.1). Daily budget via the
shared usage ledger.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.interfaces import Msg
from app.lang import current_pack, read_prompt
from app.usage.service import add_usage, tokens_used_today

_PROMPT_DIR = Path(__file__).parent / "prompts"
_MODES = ("examiner", "conversation")
_PROFILE = "examiner_roleplay"
_FEATURE = "speaking"

OVER_BUDGET_MESSAGE = "You've reached today's speaking-practice limit. Try again tomorrow."


def _opener_directive() -> str:
    """Appended to the system prompt to make the examiner open the conversation itself,
    before the learner has said anything. Paired with a neutral stage-direction cue
    (the model needs a user turn) so the reply is a spoken greeting + question."""
    return (
        "\n\n## Start the conversation\n"
        "The learner has just begun this session and hasn't spoken yet. Open the "
        f"conversation yourself: greet them warmly in simple {current_pack().name} and ask "
        "your first question to get them talking. Keep it to one or two short sentences."
    )


_OPENER_CUE = "[The learner just opened the session and is ready. Greet them and begin.]"

# Free-conversation openers (no topic picked) are the same every time, so they're
# canned rather than generated (LanguagePack.canned_openers): no LLM call, nothing
# billed, and the synthesized audio is cached once and shared across sessions. Topic
# openers are authored per topic (SpeakingTopic.openers); a topic without any falls
# back to examiner.opener. Their English is authored too, so the subtitle is free.


def canned_opener_en(text: str) -> str:
    """The authored English for a canned opener, or "" if `text` isn't one."""
    pack = current_pack()
    for mode, line in pack.canned_openers.items():
        if line == text:
            return pack.canned_openers_en[mode]
    return ""


def canned_opener(mode: str) -> str:
    """The free-conversation greeting for `mode`; unknown modes fall back to the
    examiner greeting."""
    openers = current_pack().canned_openers
    return openers.get(mode, openers["examiner"])


class SpeechNotConfigured(Exception):
    """No STT provider is configured (speech is disabled)."""


@dataclass(frozen=True)
class TurnResult:
    over_budget: bool
    transcript: str
    reply_text: str
    reply_audio: bytes | None
    provider: str
    model: str
    no_speech: bool = False


class SpeakingExaminer:
    def __init__(self, stt, tts, ai_router) -> None:
        self._stt = stt
        self._tts = tts
        self._router = ai_router

    def system_prompt(self, mode: str) -> str:
        return read_prompt(_PROMPT_DIR / f"{mode if mode in _MODES else 'examiner'}.md")

    async def turn(
        self,
        session: AsyncSession,
        user_id: int,
        *,
        audio: bytes,
        mode: str = "examiner",
        history: list[Msg] | None = None,
        daily_budget: int,
        want_audio: bool = True,
        voice: str = "",
        system_extra: str = "",
        max_tokens: int = 1024,
        today: date | None = None,
    ) -> TurnResult:
        if self._stt is None:
            raise SpeechNotConfigured("no STT provider configured")
        today = today or date.today()
        used = await tokens_used_today(session, user_id, _FEATURE, today)
        if used >= daily_budget:
            return TurnResult(True, "", OVER_BUDGET_MESSAGE, None, "", "")

        transcript = await anyio.to_thread.run_sync(
            functools.partial(self._stt.transcribe, audio=audio, lang=current_pack().code)
        )
        # R10: `audio` is used only here; it is never stored.

        # Silence (or audio that decoded to nothing) must not spend an LLM turn or
        # get billed — bail before the router runs. (H9)
        if not transcript.text.strip():
            return TurnResult(False, "", "", None, "", "", no_speech=True)

        system = self.system_prompt(mode) + system_extra
        messages = list(history or []) + [Msg("user", transcript.text)]
        reply = await anyio.to_thread.run_sync(
            functools.partial(
                self._router.run, _PROFILE, system=system, messages=messages, max_tokens=max_tokens
            )
        )
        await add_usage(
            session, user_id, _FEATURE, reply.usage.input_tokens, reply.usage.output_tokens, today
        )

        reply_audio = None
        if want_audio and self._tts is not None:
            reply_audio = await anyio.to_thread.run_sync(
                functools.partial(
                    self._tts.synthesize, text=reply.text, voice=voice, lang=current_pack().code
                )
            )

        return TurnResult(
            False, transcript.text, reply.text, reply_audio, reply.provider, reply.model
        )

    def warm(self, *, mode: str, system_extra: str, opener_text: str) -> None:
        """Pre-read a fresh session's prompt into the local model's prompt cache, so the
        first spoken turn doesn't pay the ~1 s cold prefill of the system prompt (GTX
        1070 reads ~460 tok/s). Sends exactly the prefix turn 1 will send — system +
        the opener as the first assistant message — and generates a single token.
        Best-effort and local-only: a hosted provider would bill for it."""
        try:
            if not self._router.primary(_PROFILE).startswith("ollama/"):
                return
            self._router.run(
                _PROFILE,
                system=self.system_prompt(mode) + system_extra,
                messages=[Msg("assistant", opener_text)],
                max_tokens=1,
            )
        except Exception:  # a failed warm-up only costs the old cold-prefill latency
            pass

    async def opener(
        self,
        session: AsyncSession,
        user_id: int,
        *,
        mode: str = "examiner",
        daily_budget: int,
        want_audio: bool = True,
        voice: str = "",
        system_extra: str = "",
        max_tokens: int = 1024,
        today: date | None = None,
    ) -> TurnResult:
        """The examiner's opening line — spoken before the learner says anything, so
        a session starts as a conversation instead of a cold prompt. No STT (there's
        no learner audio yet); billed against the same daily ledger as a spoken turn.
        Returns a TurnResult with an empty transcript (the opener has no utterance)."""
        today = today or date.today()
        used = await tokens_used_today(session, user_id, _FEATURE, today)
        if used >= daily_budget:
            return TurnResult(True, "", OVER_BUDGET_MESSAGE, None, "", "")

        system = self.system_prompt(mode) + system_extra + _opener_directive()
        reply = await anyio.to_thread.run_sync(
            functools.partial(
                self._router.run,
                _PROFILE,
                system=system,
                messages=[Msg("user", _OPENER_CUE)],
                max_tokens=max_tokens,
            )
        )
        await add_usage(
            session, user_id, _FEATURE, reply.usage.input_tokens, reply.usage.output_tokens, today
        )

        reply_audio = None
        if want_audio and self._tts is not None:
            reply_audio = await anyio.to_thread.run_sync(
                functools.partial(
                    self._tts.synthesize, text=reply.text, voice=voice, lang=current_pack().code
                )
            )

        return TurnResult(False, "", reply.text, reply_audio, reply.provider, reply.model)

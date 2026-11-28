"""Speaking practice API: one spoken turn (audio in → transcript + examiner reply),
the examiner's TTS audio, and turn history.

STT/TTS providers come from app.state (built from config). With speech disabled,
endpoints return a clear 503. Raw audio is read into memory, transcribed, and
discarded — never written to disk or DB (R10).
"""

from __future__ import annotations

import functools
import hashlib
import random
from datetime import UTC, date, datetime

import anyio
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.errors import TranscriptionError
from app.ai.router import AIRouter
from app.api.auth import get_current_user
from app.api.deps import get_ai_router, get_storage
from app.config.settings import Settings, get_settings
from app.db.session import get_session
from app.lang import current_pack
from app.speech.examiner import (
    SpeakingExaminer,
    SpeechNotConfigured,
    canned_opener,
    canned_opener_en,
)
from app.speech.tables import SpeakingTopicRow, SpeechTurn
from app.speech.topics import SpeakingTopic, framing
from app.speech.vocab_review import extract_review_words, resolve_new_words, resolve_to_vocab
from app.storage.interface import ObjectStorage
from app.usage.service import add_usage, tokens_used_today
from app.users.models import User

router = APIRouter(prefix="/speech", tags=["speech"])

# Conversation context fed back to the examiner: the whole session, append-only, so
# Ollama reuses its prompt cache and only reads the newest turn (~0.1 s). A sliding
# window shifts the prompt every turn and re-reads it all (~0.45 s at 3 turns on the
# 1070). Past the cap the oldest turns go a block at a time, so the cache breaks once
# per block instead of every turn. See bench/reports/speaking-history-2026-10-24.md.
_HISTORY_MAX_TURNS = 16
_HISTORY_TRIM_BLOCK = 8
_MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB — a spoken turn is seconds of audio, not this


async def _recent_history(session: AsyncSession, user_id: int, session_id: str = ""):
    from app.ai.interfaces import Msg

    q = select(SpeechTurn).where(SpeechTurn.user_id == user_id)
    # Scope context to the current conversation so changing topic (= new session)
    # starts fresh — prior-topic turns don't bleed into the examiner's context.
    if session_id:
        q = q.where(SpeechTurn.session_id == session_id)
    n = await session.scalar(select(func.count()).select_from(q.subquery()))
    over = n - _HISTORY_MAX_TURNS
    cut = 0 if over <= 0 else ((over - 1) // _HISTORY_TRIM_BLOCK + 1) * _HISTORY_TRIM_BLOCK
    rows = (await session.execute(q.order_by(SpeechTurn.id).offset(cut))).scalars().all()
    msgs: list[Msg] = []
    for turn in rows:  # oldest first
        # Opener turns have no learner utterance (empty transcript) — feed back only
        # the assistant's greeting so the examiner remembers it already spoke,
        # without a blank "user" message polluting the context.
        if turn.transcript.strip():
            msgs.append(Msg("user", turn.transcript))
        msgs.append(Msg("assistant", turn.reply_text))
    return msgs


@router.get("/topics")
async def list_topics(
    level: str,
    section: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    """Authored speaking topics for a level (optionally one section), so the learner
    can pick one to frame the session. Mirrors GET /assessment/tasks."""
    q = select(SpeakingTopicRow).where(SpeakingTopicRow.level == level)
    if section:
        q = q.where(SpeakingTopicRow.section == section)
    rows = (await session.execute(q.order_by(SpeakingTopicRow.id))).scalars().all()
    return {
        "topics": [
            {
                "id": r.id,
                "section": r.section,
                "title": r.data["title"],
                "prompt": r.data["prompt"],
                "points": r.data.get("points", []),
                # English support for the lower levels; empty at b1/b2 by design.
                "prompt_en": r.data.get("prompt_en", ""),
                "points_en": r.data.get("points_en", []),
            }
            for r in rows
        ]
    }


@router.get("/status")
async def speech_status(request: Request) -> dict:
    """Lightweight capability check so the frontend can hide/disable the Record
    button (and skip the mic-permission prompt) before speech is even attempted,
    instead of only learning it's unconfigured after a wasted record round-trip.
    `/speech/history` always 200s regardless of STT/TTS config, so it can't be
    reused for this — this is a dedicated, no-DB-query signal.
    """
    return {"available": request.app.state.stt is not None}


@router.post("/turn")
async def speech_turn(
    request: Request,
    audio: UploadFile = File(...),
    mode: str = Form("examiner"),
    topic_id: str = Form(""),
    session_id: str = Form(""),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    storage: ObjectStorage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> dict:
    stt = request.app.state.stt
    tts = request.app.state.tts
    if stt is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "speech is not configured")

    # Bound how much we pull into memory (reads at most the cap + 1 byte), and reject
    # an empty upload before touching the model — a clean 4xx, never a 500.
    data = await audio.read(_MAX_AUDIO_BYTES + 1)
    if len(data) > _MAX_AUDIO_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "audio upload too large")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty audio upload")

    # An optional topic focuses the session: its framing is appended to the system
    # prompt. Unknown/absent id → free conversation (no framing), never an error.
    system_extra = ""
    if topic_id:
        row = await session.get(SpeakingTopicRow, topic_id)
        if row is not None:
            system_extra = framing(SpeakingTopic.model_validate(row.data))

    examiner = SpeakingExaminer(stt, tts, ai_router)
    history = await _recent_history(session, user.id, session_id)
    try:
        result = await examiner.turn(
            session,
            user.id,
            audio=data,
            mode=mode,
            history=history,
            daily_budget=settings.speaking_daily_token_budget,
            voice=settings.piper_voice,
            system_extra=system_extra,
            max_tokens=settings.examiner_max_tokens,
            want_audio=False,  # lazy: synthesized on demand by GET /speech/audio
        )
    except SpeechNotConfigured:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "speech is not configured"
        ) from None
    except TranscriptionError:
        # Corrupt / not-audio upload — the model couldn't decode it. Nothing billed.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "could not decode the audio"
        ) from None

    if result.over_budget:
        return {"over_budget": True, "transcript": "", "reply_text": result.reply_text}

    # Silence → no transcript. The examiner already skipped the LLM/billing; reject
    # cleanly so we never persist a blank turn. (H9)
    if result.no_speech:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "no speech detected in the audio")

    turn = SpeechTurn(
        user_id=user.id,
        session_id=session_id or None,
        mode=mode,
        transcript=result.transcript,
        reply_text=result.reply_text,
        reply_audio_key=None,
        created_at=datetime.now(UTC).replace(tzinfo=None),
    )
    session.add(turn)
    await session.flush()

    # Lazy audio: don't synthesize here — advertise the audio URL whenever TTS is
    # configured and there's something to speak, and let GET /speech/audio produce
    # (and then cache) the WAV on first play. Returning the reply text without
    # waiting on synthesis is the perceived-latency win.
    reply_audio_url = (
        f"/speech/audio/{turn.id}" if tts is not None and result.reply_text.strip() else None
    )

    await session.commit()
    return {
        "turn_id": turn.id,
        "over_budget": False,
        "transcript": result.transcript,  # R1: learner sees what was transcribed
        "reply_text": result.reply_text,
        "reply_audio_url": reply_audio_url,
        "provider": result.provider,
        "model": result.model,
    }


@router.post("/opener")
async def speech_opener(
    request: Request,
    background: BackgroundTasks,
    mode: str = Form("examiner"),
    topic_id: str = Form(""),
    session_id: str = Form(""),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    storage: ObjectStorage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> dict:
    """The examiner's opening line for a fresh session, so it talks first instead of
    waiting for the learner. Same framing/budget as a spoken turn but no audio in;
    persisted as a turn with an empty transcript so it shows in history and grounds
    the examiner's context. Over-budget → a clean flag, never a billed call."""
    stt = request.app.state.stt
    tts = request.app.state.tts
    # Gate on STT like the record flow: with no STT the learner can't reply, so an
    # opener alone would be a dead end. Keeps availability consistent with /status.
    if stt is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "speech is not configured")

    topic = None
    if topic_id:
        row = await session.get(SpeakingTopicRow, topic_id)
        if row is not None:
            topic = SpeakingTopic.model_validate(row.data)

    reply_en = None
    if topic is not None and topic.openers:
        # Authored topic opener: like the free-conversation greeting — no LLM, nothing
        # billed, pre-voiced audio, authored English. A random variant per session,
        # never the one this learner heard last time on this topic.
        last = await session.scalar(
            select(SpeechTurn.reply_text)
            .where(
                SpeechTurn.user_id == user.id,
                SpeechTurn.reply_text.in_([o.fr for o in topic.openers]),
            )
            .order_by(SpeechTurn.id.desc())
            .limit(1)
        )
        opener = random.choice([o for o in topic.openers if o.fr != last] or topic.openers)
        reply_text, reply_en = opener.fr, opener.en
        reply_audio_key = await _canned_audio_key(
            storage, tts, reply_text, voice=settings.piper_voice
        )
    elif topic is not None:
        # Topic without authored openers: the LLM writes one framed around the task,
        # billed against the daily ledger.
        examiner = SpeakingExaminer(stt, tts, ai_router)
        result = await examiner.opener(
            session,
            user.id,
            mode=mode,
            daily_budget=settings.speaking_daily_token_budget,
            voice=settings.piper_voice,
            system_extra=framing(topic),
            max_tokens=settings.examiner_max_tokens,
            want_audio=False,  # lazy: synthesized on demand by GET /speech/audio
        )
        if result.over_budget:
            return {"over_budget": True, "reply_text": result.reply_text}
        reply_text = result.reply_text
        reply_audio_key = None
    else:
        # Free conversation: a canned greeting — no LLM, nothing billed. Its audio is
        # synthesized once and reused across every session's opener.
        reply_text = canned_opener(mode)
        reply_audio_key = await _canned_audio_key(
            storage, tts, reply_text, voice=settings.piper_voice
        )

    turn = SpeechTurn(
        user_id=user.id,
        session_id=session_id or None,
        mode=mode,
        transcript="",  # opener has no learner utterance
        reply_text=reply_text,
        reply_en=reply_en,
        reply_audio_key=reply_audio_key,
        created_at=datetime.now(UTC).replace(tzinfo=None),
    )
    session.add(turn)
    await session.flush()
    reply_audio_url = f"/speech/audio/{turn.id}" if tts is not None and reply_text.strip() else None
    await session.commit()
    # After the response is sent: prime the model's prompt cache for turn 1 while the
    # learner listens to the opener.
    background.add_task(
        SpeakingExaminer(stt, tts, ai_router).warm,
        mode=mode,
        system_extra=framing(topic) if topic is not None else "",
        opener_text=reply_text,
    )
    return {
        "turn_id": turn.id,
        "over_budget": False,
        "reply_text": reply_text,
        "reply_audio_url": reply_audio_url,
    }


async def _canned_audio_key(storage: ObjectStorage, tts, text: str, *, voice: str) -> str | None:
    """Storage key for a canned opener's audio, synthesizing it once and reusing the
    cached clip on every later session. Keyed by (voice, text) so editing an authored
    line or switching voice re-voices it. None when TTS is unconfigured."""
    if tts is None or not text.strip():
        return None
    key = f"speech/canned-{hashlib.sha1(f'{voice}|{text}'.encode()).hexdigest()[:16]}.wav"

    def _work() -> str:
        try:
            storage.get(key)  # already synthesized for this mode — reuse it
        except Exception:
            data = tts.synthesize(text=text, voice=voice, lang=current_pack().code)
            storage.put(key, data, "audio/wav")
        return key

    return await anyio.to_thread.run_sync(_work)


@router.post("/session/{session_id}/vocab-review")
async def session_vocab_review(
    session_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    settings: Settings = Depends(get_settings),
) -> dict:
    """End-of-conversation debrief: mine this session's transcript for French words
    worth reviewing and return the ones that map to real vocab cards (and aren't
    already in the learner's review deck). Read-only — the learner confirms which to
    add, then the client seeds them via POST /srs/add. Empty/unknown session → [].

    Re-runnable for a past session_id (transcripts persist), which is what lets a
    later slice resurface "words from your last conversation" if they skipped this."""
    rows = (
        (
            await session.execute(
                select(SpeechTurn)
                .where(SpeechTurn.user_id == user.id, SpeechTurn.session_id == session_id)
                .order_by(SpeechTurn.id)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return {"candidates": []}

    # Same "speaking" daily ledger as /speech/turn — skip the extraction LLM entirely
    # once the day's budget is exhausted rather than billing without limit.
    used = await tokens_used_today(session, user.id, "speaking", date.today())
    if used >= settings.speaking_daily_token_budget:
        return {"candidates": [], "over_budget": True}

    words, result = await extract_review_words(ai_router, rows)
    if result is not None:
        # Bill the extraction against the same daily ledger as spoken turns.
        await add_usage(
            session,
            user.id,
            "speaking",
            result.usage.input_tokens,
            result.usage.output_tokens,
            date.today(),
        )
        await session.commit()
    candidates = await resolve_to_vocab(session, user.id, words)
    # Rich tier (Slice 3c): words the learner used that aren't in the content bank and
    # aren't already personal cards — offered for one-click enrich-and-add to their deck.
    new_words = await resolve_new_words(session, user.id, words)
    return {"candidates": candidates, "new_words": new_words}


@router.get("/last-session")
async def last_session(
    exclude: str = "",
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    """The learner's most recent prior conversation (session_id), so the client can
    offer to resurface its review words — "words from your last conversation" — when
    they skipped the end-of-conversation review. Cheap (no LLM); pass `exclude` to
    skip the session they're currently in. None → no prior session."""
    q = select(SpeechTurn.session_id).where(
        SpeechTurn.user_id == user.id, SpeechTurn.session_id.is_not(None)
    )
    if exclude:
        q = q.where(SpeechTurn.session_id != exclude)
    sid = await session.scalar(q.order_by(SpeechTurn.id.desc()).limit(1))
    return {"session_id": sid}


@router.get("/audio/{turn_id}")
async def speech_audio(
    request: Request,
    turn_id: int,
    session: AsyncSession = Depends(get_session),
    storage: ObjectStorage = Depends(get_storage),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    turn = await session.get(SpeechTurn, turn_id)
    if turn is None or turn.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no audio for this turn")

    # Cache hit: audio was already synthesized on a prior play — serve it.
    if turn.reply_audio_key:
        try:
            data = await anyio.to_thread.run_sync(lambda: storage.get(turn.reply_audio_key))
        except Exception:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "audio asset not found") from None
        return Response(content=data, media_type="audio/wav")

    # Cache miss: synthesize now (lazy), persist so repeat plays are instant.
    tts = request.app.state.tts
    if tts is None or not turn.reply_text.strip():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no audio for this turn")
    data = await anyio.to_thread.run_sync(
        lambda: tts.synthesize(
            text=turn.reply_text, voice=settings.piper_voice, lang=current_pack().code
        )
    )
    key = f"speech/{turn.id}.wav"
    await anyio.to_thread.run_sync(lambda: storage.put(key, data, "audio/wav"))
    turn.reply_audio_key = key
    await session.commit()
    return Response(content=data, media_type="audio/wav")


@router.get("/history")
async def speech_history(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    rows = (
        (
            await session.execute(
                select(SpeechTurn).where(SpeechTurn.user_id == user.id).order_by(SpeechTurn.id)
            )
        )
        .scalars()
        .all()
    )
    return {
        "turns": [
            {
                "turn_id": t.id,
                "mode": t.mode,
                "transcript": t.transcript,
                "reply_text": t.reply_text,
                "reply_audio_url": f"/speech/audio/{t.id}" if t.reply_audio_key else None,
                # Present only once the learner has asked for it (or for a canned
                # opener, whose English is authored) — subtitles are on demand.
                "reply_en": t.reply_en or canned_opener_en(t.reply_text) or None,
            }
            for t in rows
        ]
    }


def _translate_system(language: str) -> str:
    return (
        f"You translate one line of {language} into natural English for a language learner.\n"
        f"Rules: output ONLY the English translation — no quotes, no notes, no {language}, "
        "no preamble. Keep it one line. Match the register: a friendly spoken line stays "
        "friendly and spoken, not formal prose."
    )


@router.post("/turn/{turn_id}/translate")
async def speech_turn_translate(
    turn_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    settings: Settings = Depends(get_settings),
) -> dict:
    """English subtitle for one examiner line, on demand.

    On demand rather than always-on: translating every turn would double the LLM
    work on the slowest interaction in the app. The result is cached on the row,
    so a line is translated (and billed) once however often it is toggled, and a
    canned opener never costs anything at all — its English is authored.
    """
    from app.ai.interfaces import Msg

    turn = (
        await session.execute(
            select(SpeechTurn).where(SpeechTurn.id == turn_id, SpeechTurn.user_id == user.id)
        )
    ).scalar_one_or_none()
    if turn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such turn")

    if turn.reply_en:
        return {"reply_en": turn.reply_en, "cached": True}
    authored = canned_opener_en(turn.reply_text)
    if authored:
        return {"reply_en": authored, "cached": True}
    if not turn.reply_text.strip():
        return {"reply_en": "", "cached": True}

    # Same daily ledger as a spoken turn: past the budget, say so rather than bill on.
    used = await tokens_used_today(session, user.id, "speaking", date.today())
    if used >= settings.speaking_daily_token_budget:
        return {"reply_en": "", "over_budget": True}

    result = await anyio.to_thread.run_sync(
        functools.partial(
            ai_router.run,
            "speech_translate",
            system=_translate_system(current_pack().name),
            messages=[Msg(role="user", content=turn.reply_text)],
            max_tokens=300,
        )
    )
    await add_usage(
        session,
        user.id,
        "speaking",
        result.usage.input_tokens,
        result.usage.output_tokens,
        date.today(),
    )
    turn.reply_en = result.text.strip()
    await session.commit()
    return {"reply_en": turn.reply_en, "cached": False}

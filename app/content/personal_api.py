"""Personal vocab deck API (Slice E): preview an enrichment, add a card, list "My
deck", and serve a card's pronunciation (synthesized lazily).

The add flow is two steps so the learner confirms before anything is stored:
  POST /vocab/personal/preview  {word}      -> {fr,en,pos,gender,ipa,audio_url}
  POST /vocab/personal          {fr,en,...}  -> stores the card + seeds its SRS review

Lookups are cached durably and shared (`vocab_lookup`, see app/content/lookup.py), so a
repeat lookup is a DB read and an added card reuses the lookup's pronunciation clip.

Personal cards then appear in the normal review queue (/srs/queue routes `uv:` keys to
the user_vocab table) and ride the same FSRS loop as content cards.
"""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import AfterValidator, BaseModel, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.router import AIRouter
from app.api.auth import get_current_user
from app.api.deps import get_ai_router, get_storage, require_lexicon
from app.config.settings import Settings, get_settings
from app.content import dictionary, lexicon
from app.content.api import card_audio_key
from app.content.enrich import _POS_VALUES, gender_table, strip_leading_article
from app.content.lookup import (
    cached_lookup,
    fold_slug,
    fresh_lookup,
    heal_gloss,
    heal_ipa,
    lookup_payload,
    stored_lookup,
    voice_with_ipa,
)
from app.content.personal import (
    EmptyLemmaError,
    add_personal,
    card_payload,
    get_personal,
    list_personal,
)
from app.content.tables import UserVocab, VocabLookup
from app.db.session import get_session
from app.lang import current_pack
from app.speech.vocab_review import find_content_match
from app.srs.service import seed_cards
from app.storage.interface import ObjectStorage
from app.usage.service import add_usage, tokens_used_today
from app.users.models import User

router = APIRouter(prefix="/vocab/personal", tags=["personal-vocab"])


def _nfkc(word: str) -> str:
    return unicodedata.normalize("NFKC", word)  # ligature glyphs (ﬁn) are letters (QA 1178)


def _plain_word(word: str) -> str:
    """Letters, spaces, hyphen, apostrophe and period only (QA 1262): markup or digits
    would become the shared headword and its audio."""
    if not all(c.isalpha() or c in " -'\u2019." for c in word):
        raise ValueError("enter a single word or short phrase: letters only, no markup or digits")
    return word


Word = Annotated[
    str, Field(min_length=1, max_length=80), AfterValidator(_nfkc), AfterValidator(_plain_word)
]


class PreviewBody(BaseModel):
    word: Word


class AddBody(BaseModel):
    fr: str = Field(min_length=1, max_length=128)
    en: str = Field(min_length=1, max_length=255)
    # Closed sets (QA 1235: "zzz"/"q" were stored and rendered as badges): the parts of
    # speech lookup and authored cards produce, and the content model's genders.
    gender: Literal["", "m", "f", "n", "mf"] = ""
    pos: Literal["", *sorted(_POS_VALUES | {"numeral", "interjection"})] = ""
    ipa: str = Field(default="", max_length=64)  # accepted, ignored: IPA comes from Piper
    source: str = Field(default="manual", max_length=32)

    @model_validator(mode="after")
    def _gender_is_for_nouns(self) -> AddBody:
        if self.gender and self.pos not in ("", "noun"):  # QA 1259: correr is no masculine
            raise ValueError("gender only applies to a noun")
        if self.gender and self.gender not in current_pack().noun_genders:
            raise ValueError(f"{current_pack().name} nouns have no gender {self.gender!r}")
        return self


async def _lookup(
    request: Request,
    session: AsyncSession,
    user: User,
    ai_router: AIRouter,
    storage: ObjectStorage,
    settings: Settings,
    word: str,
) -> tuple[VocabLookup | None, bool]:
    """(row, over_budget). A word anyone looked up before is a free DB read; a new one
    costs one Piper run plus, when the dictionary lacks it, one LLM call metered on the
    daily 'vocab' budget, then cached."""
    try:
        row = await cached_lookup(session, word)
    except EmptyLemmaError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "word has no letters to make a card from"
        ) from None
    if row is not None:
        tts = getattr(request.app.state, "tts", None)
        if not row.ipa and tts is not None:  # a cold first run left it empty (QA 881)
            await heal_ipa(session, tts, row, settings.word_voice)
        await heal_gloss(session, row)
        return row, False
    used = await tokens_used_today(session, user.id, "vocab", date.today())
    over_budget = used >= settings.vocab_daily_token_budget
    row, llm = await fresh_lookup(
        session,
        None if over_budget else ai_router,  # a dictionary word still costs nothing
        getattr(request.app.state, "tts", None),
        storage,
        word,
        voice=settings.word_voice,
        table=gender_table(),
    )
    if llm is not None:
        await add_usage(
            session, user.id, "vocab", llm.usage.input_tokens, llm.usage.output_tokens, date.today()
        )
    await session.commit()
    if row is None and over_budget:  # zébu typed, "zebu" cached: a DB read is free (QA 1180)
        row = await session.get(VocabLookup, fold_slug(word))
    return row, over_budget and row is None


def _singular(word: str) -> str:
    """A plural noun as the word a card is for: livres -> livre, les enfants -> enfant
    (QA 1164), so it finds the course card or shares the singular's lookup. A plural
    article (les / des) goes too: the singular's gender comes from the table."""
    head, _, last = word.strip().rpartition(" ")
    one = lexicon.singular(last)
    if one == last or head.lower() not in ("", *current_pack().lexis.plural_articles):
        return word
    return one


def _not_found(word: str) -> HTTPException:
    return HTTPException(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        f"Couldn't find a meaning for \u201c{word.strip()}\u201d"
        " \u2014 check the spelling and try again.",
    )


@router.post("/preview", dependencies=[Depends(require_lexicon)])
async def preview(
    body: PreviewBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    storage: ObjectStorage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Look a word up (meaning, gender, IPA, pronunciation) for the learner to
    review before adding. A word already in the course vocab is returned from the content
    bank as `in_course` (no model call, nothing to add — it's in their reviews already)."""
    word = _singular(body.word)
    match = await find_content_match(session, word)
    if match is not None:
        d = match.data
        return {
            "also": dictionary.alternatives(strip_leading_article(word), d.get("fr", "")),
            "enrichment": {
                "fr": d.get("fr", ""),
                "en": d.get("en", ""),
                "pos": d.get("pos", ""),
                "gender": d.get("gender", ""),
                "ipa": d.get("ipa", ""),
                "gender_source": "course",
                "audio_url": f"/content/audio/{card_audio_key(match.level, d)}",
            },
            "in_course": match.level,
        }
    row, over_budget = await _lookup(request, session, user, ai_router, storage, settings, word)
    if over_budget:
        return {"enrichment": None, "over_budget": True}
    if row is None:
        raise _not_found(body.word)
    also = dictionary.alternatives(strip_leading_article(word), row.fr)
    return {"enrichment": lookup_payload(row), "also": also}


@router.get("/lookup-audio/{slug}")
async def lookup_audio(
    request: Request,
    slug: str,
    session: AsyncSession = Depends(get_session),
    storage: ObjectStorage = Depends(get_storage),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Pronunciation of a looked-up word, so the learner can hear it before adding."""
    row = await session.get(VocabLookup, slug)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such word")
    return await _serve_audio(request, session, storage, settings, row, f"vocablookup/{slug}.wav")


@router.post("")
async def add(
    body: AddBody,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    """Store a personal card and seed its SRS review. Idempotent per word — re-adding
    returns the existing card without resetting its progress (`added` is False)."""
    try:
        row, created = await add_personal(
            session,
            user.id,
            fr=body.fr,
            en=body.en,
            gender=body.gender,
            pos=body.pos,
            source=body.source or "manual",
        )
    except EmptyLemmaError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "word has no letters to make a card from"
        ) from None
    looked_up = await stored_lookup(session, row.fr)
    if created:  # IPA is Piper's, never the client's (QA 870); "" without a lookup row
        row.ipa = looked_up.ipa if looked_up else ""
    if row.audio_key is None:
        row.audio_key = looked_up.audio_key if looked_up else None
    seeded = await seed_cards(session, user.id, [row.card_key])
    await session.commit()
    return {"card": card_payload(row), "added": created, "review_seeded": seeded > 0}


class FromWordBody(BaseModel):
    word: Word
    source: str = Field(default="speaking", max_length=32)


@router.post("/from-word", dependencies=[Depends(require_lexicon)])
async def add_from_word(
    body: FromWordBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    ai_router: AIRouter = Depends(get_ai_router),
    storage: ObjectStorage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> dict:
    """One-click look-up-and-add: the Speaking rich tier (Slice 3c) uses this to add a
    spoken word the learner reached for. Shares /preview's cached lookup."""
    word = _singular(body.word)
    if await find_content_match(session, word) is not None:
        # Already a real content-bank word — the intended Speaking UI flow never offers
        # these (resolve_new_words filters them out first), but a caller hitting this
        # endpoint directly must not mint a duplicate `uv:` card for it.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "word is already in the content bank"
        )
    result, over_budget = await _lookup(request, session, user, ai_router, storage, settings, word)
    if over_budget:
        return {"card": None, "added": False, "over_budget": True}
    if result is None:
        raise _not_found(body.word)
    try:
        row, created = await add_personal(
            session,
            user.id,
            fr=result.fr,
            en=result.en,
            gender=result.gender,
            pos=result.pos,
            ipa=result.ipa,
            source=body.source or "speaking",
        )
        row.audio_key = row.audio_key or result.audio_key
    except EmptyLemmaError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "word has no letters to make a card from"
        ) from None
    seeded = await seed_cards(session, user.id, [row.card_key])
    await session.commit()
    return {"card": card_payload(row), "added": created, "review_seeded": seeded > 0}


@router.get("")
async def my_deck(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    rows = await list_personal(session, user.id)
    return {"cards": [card_payload(v) for v in rows]}


@router.get("/audio/{card_key}")
async def personal_audio(
    request: Request,
    card_key: str,
    session: AsyncSession = Depends(get_session),
    storage: ObjectStorage = Depends(get_storage),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Pronunciation for a personal card, synthesized on first play and cached (lazy
    TTS, same pattern as GET /speech/audio). No pre-built clip for user words."""
    card = await get_personal(session, user.id, card_key)
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such card")
    return await _serve_audio(
        request, session, storage, settings, card, f"uservocab/{user.id}/{card.id}.wav"
    )


async def _serve_audio(
    request: Request,
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    row: UserVocab | VocabLookup,
    key: str,
) -> Response:
    """Serve `row`'s stored clip, or synthesize `row.fr` once, store it at `key`, and
    remember it on the row (lazy TTS, same pattern as GET /speech/audio). `row.ipa` is
    unconditionally overwritten with the IPA Piper produces on a fresh synthesis; a cached
    clip with an empty IPA is healed on play (`heal_ipa`). Stale non-empty IPA (old LLM
    guesses, QA 869) is `scripts/backfill_ipa.py`'s job, so plays stay one storage read."""
    tts = request.app.state.tts
    if row.audio_key:
        try:
            data = await anyio.to_thread.run_sync(lambda: storage.get(row.audio_key))
        except Exception:
            data = None  # cached key missing — fall through and re-synthesize
        if data is not None:
            if not row.ipa and tts is not None:
                await heal_ipa(session, tts, row, settings.word_voice)
            return Response(content=data, media_type="audio/wav")

    if tts is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no audio available")
    data, ipa = await anyio.to_thread.run_sync(
        lambda: voice_with_ipa(tts, row.fr, settings.word_voice)
    )
    await anyio.to_thread.run_sync(lambda: storage.put(key, data, "audio/wav"))
    row.audio_key = key
    if ipa:
        row.ipa = ipa  # unconditional: replaces any stale/wrong IPA (QA 868)
    await session.commit()
    return Response(content=data, media_type="audio/wav")

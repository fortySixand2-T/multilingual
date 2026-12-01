from __future__ import annotations

from fastapi import APIRouter, Request

from app.lang import get_pack

router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict:
    state = request.app.state
    cache = getattr(state, "cache", None)
    pack = get_pack(state.settings.language)
    return {
        "status": "ok",
        "version": state.settings.app_version,
        "providers": state.registry.names(),
        "profiles": state.ai_router.profiles(),
        "cache": cache.name if cache is not None else None,
        # The SPA reads its language labels from here (web/src/language.tsx).
        "language": {
            "code": pack.code,
            "name": pack.name,
            "locale": pack.locale,
            "ui": pack.ui,
            "has_lexicon": pack.has_lexicon,
            "lexicon_credit": dict(zip(("what", "name", "url"), pack.lexis.credit, strict=True)),
            "typed_spellings": pack.typed_spellings,
        },
    }

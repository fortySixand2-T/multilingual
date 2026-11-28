"""Shared FastAPI dependencies."""

from __future__ import annotations

from fastapi import HTTPException, Request, status

from app.ai.router import AIRouter
from app.lang import current_pack
from app.storage.interface import ObjectStorage


def get_ai_router(request: Request) -> AIRouter:
    """The app's AI router (from app.state). Overridable in tests with a fake."""
    return request.app.state.ai_router


def get_storage(request: Request) -> ObjectStorage:
    """The app's object storage (from app.state). Overridable in tests."""
    return request.app.state.storage


def require_lexicon() -> None:
    """Word lookup and word forms run on the language pack's lexicon tables and
    lexicographer prompts; a pack without a lexicon turns them off (404)."""
    pack = current_pack()
    if not pack.has_lexicon:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"word lookup isn't available in {pack.name} yet"
        )

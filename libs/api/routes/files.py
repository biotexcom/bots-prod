"""`GET /files/{token}` — the conversation thread's word-links (fix-2 §4.8).

A thread line renders its files as links on our own domain; opening one in
Telegram's built-in webview lands here. The route is thin (fastapi-patterns):
resolve the token, fetch the file from Telegram, stream it back. No business
logic, no auth beyond the token — the link is opened from the manager's own
chat and the token IS the credential.

Two fetch branches, decided by the SAME setting the infra provider reads:
- PROD runs the local Bot API for this bot (`is_local=True`), so `getFile`
  returns an absolute ON-DISK path — served straight from disk, no size cap.
- DEV (cloud Bot API) downloads into memory; the cloud caps `getFile` at 20 MB
  (official FAQ), so a bigger file degrades honestly to a 404 + a log.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)
from cachetools import TTLCache
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse

from libs.core.config import Settings
from libs.files.link_tokens import LinkTokenService

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

# Per-client-host request count, resets every 60 s (the webapp/error shape).
# `request.client.host` is the REAL client only because prod uvicorn runs with
# `--proxy-headers` (deployment/prod/Dockerfile CMD — pinned by
# tests/libs/api/test_files_route.py); without it every visitor behind Caddy
# shares ONE bucket.
_rate_limit: TTLCache[str, int] = TTLCache(maxsize=10_000, ttl=60)
_MAX_REQUESTS_PER_MINUTE = 30

# The file is medical and the link is temporary — never let a proxy keep it.
_NO_STORE = {"Cache-Control": "no-store, private"}

_MEDIA_TYPES = {
    "photo": "image/jpeg",
    "video": "video/mp4",
    "document": "application/octet-stream",
}


def _media_type(kind: str) -> str:
    return _MEDIA_TYPES.get(kind, "application/octet-stream")


@router.get("/files/{token}")
async def serve_file(
    token: str,
    request: Request,
    links: FromDishka[LinkTokenService],
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> Response:
    """Serve one linked file, or 404 — expired and never-existed look alike."""
    host = request.client.host if request.client is not None else "unknown"
    count = _rate_limit.get(host, 0)
    if count >= _MAX_REQUESTS_PER_MINUTE:
        raise HTTPException(status_code=429, detail="rate_limit_exceeded")
    _rate_limit[host] = count + 1

    target = await links.resolve(token)
    if target is None:
        # No oracle: a killed token and a made-up one answer identically.
        raise HTTPException(status_code=404, detail="not_found")

    try:
        file = await bot.get_file(target.file_id)
    except TelegramBadRequest as exc:
        # A bad/expired file_id is the client's problem, not ours.
        logger.info("file_link_unfetchable", kind=target.kind, error=str(exc))
        raise HTTPException(status_code=404, detail="not_found") from None
    except (TelegramNetworkError, TelegramServerError) as exc:
        # A manager clicked a link and got nothing — this must page.
        logger.error("file_link_fetch_failed", kind=target.kind, error=str(exc))
        raise HTTPException(status_code=502, detail="upstream_unavailable") from exc

    if file.file_path is None:
        logger.error("file_link_no_path", kind=target.kind)
        raise HTTPException(status_code=502, detail="upstream_unavailable") from None

    logger.info("file_link_served", kind=target.kind, size=file.file_size)
    if settings.lab.bot_api_base_url:
        # PROD: `file_path` is an absolute path on the shared volume.
        return FileResponse(
            file.file_path,
            media_type=_media_type(target.kind),
            headers=_NO_STORE,
        )
    try:
        downloaded = await bot.download_file(file.file_path)
    except (TelegramNetworkError, TelegramServerError) as exc:
        # Same class of upstream I/O as get_file above — same 502 + page
        # (post-work reviewer finding: this leg was the one left bare).
        logger.error("file_link_download_failed", kind=target.kind, error=str(exc))
        raise HTTPException(status_code=502, detail="upstream_unavailable") from exc
    if downloaded is None:
        logger.error("file_link_download_empty", kind=target.kind)
        raise HTTPException(status_code=502, detail="upstream_unavailable") from None
    return Response(
        content=downloaded.read(),
        media_type=_media_type(target.kind),
        headers=_NO_STORE,
    )

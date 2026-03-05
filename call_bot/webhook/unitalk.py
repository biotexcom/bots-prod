"""Unitalk CALL_END webhook handler."""

import structlog
from aiohttp import web
from pydantic import ValidationError

from call_bot.webhook.models import CallEndPayload

logger = structlog.get_logger(__name__)

_ANSWER_STATE = "ANSWER"


def _map_call_state(unitalk_state: str) -> str:
    """Map Unitalk call state to internal call_state."""
    return "reached" if unitalk_state == _ANSWER_STATE else "not_reached"


async def handle_call_end(request: web.Request) -> web.Response:
    """Handle Unitalk CALL_END webhook."""
    # 1. Verify secret
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != request.app["webhook_secret"]:
        return web.Response(status=403)

    # 2. Parse JSON
    try:
        raw = await request.json()
    except (ValueError, UnicodeDecodeError):
        return web.Response(status=400)

    # 3. Ignore non-CALL_END events
    logger.info("webhook_received", webhook_event=raw.get("event"))
    if raw.get("event") != "CALL_END":
        return web.Response(status=200)

    # 4. Validate payload
    try:
        payload = CallEndPayload.model_validate(raw)
    except ValidationError:
        logger.warning("invalid_webhook_payload")
        return web.Response(status=400)

    # 5. Parse composite meta: "contact_id:telegram_id"
    parts = payload.call.meta.split(":", 1)
    if len(parts) != 2:
        logger.warning("invalid_meta_format", meta=payload.call.meta)
        return web.Response(status=200)

    try:
        contact_id = int(parts[0])
        telegram_id = int(parts[1])
    except ValueError:
        logger.warning("invalid_meta_ids", meta=payload.call.meta)
        return web.Response(status=200)

    logger.info(
        "webhook_call_end",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
        meta=payload.call.meta,
    )

    # 6. Map state and store result
    call_state = _map_call_state(payload.call.state)
    try:
        await request.app["result_store"].store_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            call_state=call_state,
            seconds_talk=payload.call.seconds_talk,
        )
    except Exception:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            call_state=call_state,
        )
        return web.Response(status=200)

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        call_state=call_state,
    )

    # 7. Trigger dialog redraw (best-effort)
    try:
        bg_factory = request.app["bg_factory"]
        bot = request.app["bot"]
        bg = bg_factory.bg(bot=bot, user_id=telegram_id, chat_id=telegram_id)
        await bg.update({})
    except Exception:
        logger.exception("bg_update_failed", telegram_id=telegram_id)

    return web.Response(status=200)


def create_unitalk_routes(app: web.Application) -> None:
    """Register Unitalk webhook routes on aiohttp app."""
    app.router.add_post("/webhook/unitalk", handle_call_end)

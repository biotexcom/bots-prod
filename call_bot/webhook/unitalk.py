"""Unitalk CALL_END webhook handler."""

import hmac

import structlog
from aiogram import Bot
from aiohttp import web
from pydantic import ValidationError

from call_bot.features.trainee.render import render_card
from call_bot.models.card_data import CardData
from call_bot.webhook.models import CallEndPayload
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


async def handle_call_end(request: web.Request) -> web.Response:
    """Handle Unitalk CALL_END webhook."""
    # 1. Verify secret
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, request.app["webhook_secret"]):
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
        unitalk_id=payload.call.id,
        unitalk_state=payload.call.state,
        direction=payload.call.direction,
        source=payload.call.source,
        call_from=payload.call.call_from,
        call_to=payload.call.to,
        seconds_talk=payload.call.seconds_talk,
        seconds_full_time=payload.call.seconds_full_time,
        meta=payload.call.meta,
    )

    # 6. Store result in RedisCallState
    call_state = request.app["call_state"]
    try:
        await call_state.set_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=payload.call.state,
            seconds_talk=payload.call.seconds_talk,
        )
    except Exception:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=payload.call.state,
        )
        bot: Bot = request.app["bot"]
        settings: Settings = request.app["settings"]
        await notify_error_topic(
            bot,
            settings.call.topic_group_id,
            settings.call.error_topic_id,
            f"Webhook store_result failed: contact_id={contact_id}, "
            f"telegram_id={telegram_id}, state={payload.call.state}",
        )
        return web.Response(status=200)

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )

    # 7. Render card immediately (best-effort)
    try:
        reader = request.app["reader"]
        session = request.app["session"]
        bot = request.app["bot"]

        # Read lang from call state (stored when trainee clicked "Call")
        raw_state = await call_state.get_state(telegram_id, contact_id)
        _lang_var.set("ru")  # default, webhook doesn't have lang context

        contact = await reader.get_by_id(contact_id)
        msg_id = await session.get_msg_id(telegram_id)
        data = CardData(contact=contact, call_state=raw_state, msg_id=msg_id)
        await render_card(bot, telegram_id, data, session)
    except Exception:
        logger.exception("webhook_render_failed", telegram_id=telegram_id)

    return web.Response(status=200)


def create_unitalk_routes(app: web.Application) -> None:
    """Register Unitalk webhook routes on aiohttp app."""
    app.router.add_post("/webhook/unitalk", handle_call_end)

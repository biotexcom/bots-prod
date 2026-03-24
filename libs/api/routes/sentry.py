"""Sentry alert webhook -> Telegram error topic."""

import hashlib
import hmac

import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

from libs.config import Settings

logger = structlog.get_logger(__name__)


class _SentryEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = ""
    message: str = ""
    web_url: str = ""
    url: str = ""
    project_name: str = ""


class _SentryData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event: _SentryEvent = _SentryEvent()
    triggered_rule: str = ""


class SentryAlert(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: str = ""
    data: _SentryData = _SentryData()


def _format_alert(alert: SentryAlert) -> str:
    """Format Sentry alert as Telegram HTML message."""
    event = alert.data.event
    heading = event.title or event.message or "Sentry Alert"
    parts = [f"<b>{heading}</b>"]
    if alert.data.triggered_rule:
        parts.append(f"Rule: {alert.data.triggered_rule}")
    if event.project_name:
        parts.append(f"Project: {event.project_name}")
    link = event.web_url or event.url
    if link:
        parts.append(f'<a href="{link}">Open in Sentry</a>')
    return "\n".join(parts)


async def _verify_sentry_secret(request: Request) -> None:
    """Verify Sentry webhook signature (HMAC-SHA256)."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    if not settings.sentry_webhook_secret:
        logger.warning("sentry_webhook_no_secret_configured")
        return
    signature = request.headers.get("Sentry-Hook-Signature", "")
    body = await request.body()
    expected = hmac.new(
        settings.sentry_webhook_secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=403)


router = APIRouter(route_class=DishkaRoute)


@router.post("/webhook/sentry", dependencies=[Depends(_verify_sentry_secret)])
async def handle_sentry_alert(
    alert: SentryAlert,
    request: Request,
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> Response:
    """Receive Sentry alert and forward to Telegram error topic."""
    resource = request.headers.get("Sentry-Hook-Resource", "")
    logger.info("sentry_webhook_received", action=alert.action, resource=resource)
    if alert.action != "triggered":
        return Response(status_code=200)

    if not settings.error_topic_group_id or not settings.error_topic_id:
        logger.warning("sentry_alert_no_topic_configured")
        return Response(status_code=200)

    text = _format_alert(alert)
    try:
        await bot.send_message(
            chat_id=settings.error_topic_group_id,
            message_thread_id=settings.error_topic_id,
            text=text,
        )
    except Exception:
        logger.exception("sentry_alert_send_failed")

    return Response(status_code=200)

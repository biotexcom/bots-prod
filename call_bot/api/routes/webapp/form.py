"""Webapp form endpoints — GET + PUT contact form data."""

from __future__ import annotations

import asyncio

import structlog
from redis.exceptions import RedisError
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    FormResponse,
    FormUpdateRequest,
    TelegramUser,
)
from call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    PhoneValidationError,
)
from call_bot.features.trainee.render_card import render_card
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import CardDataFetcher, FormReader, FormWriter
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)


@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(
    contact_id: int,
    user: TelegramUser = _get_user,
    form_reader: FromDishka[FormReader] = ...,  # type: ignore[assignment]
):
    """Return contact form data for editing."""
    try:
        return await form_reader.get_form(contact_id, telegram_id=user.id)
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None


@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = _get_user,
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
    card_fetcher: FromDishka[CardDataFetcher] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    session: FromDishka[RedisTraineeSession] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    """Update contact form data and re-render card."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone, country_code=p.country_code, is_primary=p.is_primary,
            has_telegram=p.has_telegram, telegram_username=p.telegram_username,
            has_whatsapp=p.has_whatsapp,
        )
        for p in body.phones
    ]
    try:
        await form_writer.update_form(
            contact_id,
            telegram_id=user.id,
            name=body.name,
            city=body.city,
            age=body.age,
            height=body.height,
            weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type,
            phones=phone_updates,
        )
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None

    logger.info("form_saved", contact_id=contact_id, user_id=user.id)

    # Re-render card with updated data (best-effort)
    await _try_rerender_card(
        user.id, contact_id, card_fetcher, bot, session, settings,
    )

    return {"ok": True}


async def _try_rerender_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    session: RedisTraineeSession,
    settings: Settings,
) -> None:
    """Re-render card after form save. Best-effort — errors logged, not raised."""
    try:
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            if data.msg_id is None:
                return
            await render_card(
                bot, telegram_id, data, session,
                webapp_url=settings.call.webapp_url,
            )
    except* ContactNotFoundError:
        logger.warning(
            "form_rerender_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* (RedisError, asyncio.TimeoutError):
        logger.exception(
            "form_rerender_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* Exception:
        logger.exception(
            "form_rerender_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

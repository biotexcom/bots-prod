"""Webapp form endpoints — GET + PUT contact form data."""

from __future__ import annotations

import asyncio

import asyncpg
import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException
from redis.exceptions import RedisError

from apps.call_bot.api.routes.webapp.auth import get_telegram_user
from apps.call_bot.api.routes.webapp.schemas import (
    FormResponse,
    FormUpdateRequest,
    TelegramUser,
)
from apps.call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    ManualAddRefused,
    PhoneValidationError,
)
from apps.call_bot.features.trainee.render_card import render_card
from apps.call_bot.models.form_data import FormData
from apps.call_bot.services.contact_form_service import PhoneUpdate
from apps.call_bot.services.protocols import CardDataFetcher, FormReader, FormWriter
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import CardFetcher as PotCardFetcher
from apps.potential.services.webapp_card_rerender import try_rerender_potential_card
from libs.core.config import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)


@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(
    contact_id: int,
    user: TelegramUser = _get_user,
    form_reader: FromDishka[FormReader] = ...,  # type: ignore[assignment]
) -> FormData:
    """Return contact form data for editing."""
    try:
        return await form_reader.get_form(contact_id, telegram_id=user.id)
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None


@router.put("/form/{contact_id}")
async def update_form(  # noqa: PLR0913
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = _get_user,
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
    card_fetcher: FromDishka[CardDataFetcher] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
    pot_card_fetcher: FromDishka[PotCardFetcher] = ...,  # type: ignore[assignment]
    pot_session: FromDishka[RedisPotentialSession] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    """Update contact form data and re-render active cards (call + potential)."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone,
            country_code=p.country_code,
            is_primary=p.is_primary,
            has_telegram=p.has_telegram,
            telegram_username=p.telegram_username,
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
    except ManualAddRefused as e:
        # The typed number lives on another live card — the service already
        # logged form_edit_phone_conflict with both ids for the error topic.
        raise HTTPException(status_code=409, detail=e.code.value) from None
    except (asyncpg.PostgresError, asyncpg.InterfaceError):
        logger.exception("form_update_db_failure", user_id=user.id)
        raise HTTPException(status_code=500, detail="db_error") from None

    logger.info("form_saved", contact_id=contact_id, user_id=user.id)

    await _try_rerender_card(
        user.id,
        contact_id,
        card_fetcher,
        bot,
        settings,
    )

    await try_rerender_potential_card(
        user.id,
        contact_id,
        pot_card_fetcher,
        pot_session,
        bot,
        settings.call.webapp_url,
    )

    return {"ok": True}


async def _try_rerender_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    settings: Settings,
) -> None:
    """Re-render card after form save. Best-effort — errors logged, not raised."""
    try:
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            if data.msg_id is None:
                return
            await render_card(
                bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )
    except* ContactNotFoundError:
        logger.warning(
            "form_rerender_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* (TimeoutError, RedisError):
        logger.exception(
            "form_rerender_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* Exception:
        # Distinct event: a genuine bug in render_card must be visible AS a bug
        # in the error topic, not masked as a transient infra blip.
        logger.exception(
            "form_rerender_unexpected_error",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

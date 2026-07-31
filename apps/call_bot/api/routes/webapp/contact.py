"""Webapp contact creation endpoint — POST /api/webapp/contact."""

from __future__ import annotations

import asyncpg
import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException
from redis.exceptions import RedisError

from apps.call_bot.api.routes.webapp.auth import get_telegram_user
from apps.call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    TelegramUser,
)
from apps.call_bot.errors import (
    ManualAddRefusalCode,
    ManualAddRefused,
    PhoneValidationError,
)
from apps.call_bot.features.trainee.render_batch import fire_and_forget_batch_render
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.contact_form_service import PhoneUpdate
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import ContactCreator
from libs.core.config import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
    session: FromDishka[RedisTraineeSession] = ...,  # type: ignore[assignment]
    call_state: FromDishka[RedisCallState] = ...,  # type: ignore[assignment]
    main_msg: FromDishka[MainMessageService] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
) -> dict[str, int]:
    """Create a new contact assigned to the authenticated trainee."""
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
        outcome = await contact_creator.create_contact(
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
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None
    except ManualAddRefused as e:
        if e.code is ManualAddRefusalCode.TWO_CARDS:
            # A developer has to look at these two cards — automatic merging of
            # two people is forbidden (LOCKED §8), so page the error topic.
            logger.error(
                "manual_add_phone_conflict",
                user_id=user.id,
                contact_ids=list(e.contact_ids),
            )
        raise HTTPException(status_code=409, detail=e.code.value) from None
    except (asyncpg.PostgresError, asyncpg.InterfaceError):
        logger.exception("contact_create_db_failure", user_id=user.id)
        raise HTTPException(status_code=500, detail="db_error") from None

    contact_id = outcome.contact_id
    logger.info(
        "contact_created",
        contact_id=contact_id,
        user_id=user.id,
        adopted=outcome.adopted,
    )

    await _close_add_contact_block(
        user.id,
        session=session,
        call_state=call_state,
        main_msg=main_msg,
        bot=bot,
        settings=settings,
    )
    return {"contact_id": contact_id}


async def _close_add_contact_block(
    telegram_id: int,
    *,
    session: RedisTraineeSession,
    call_state: RedisCallState,
    main_msg: MainMessageService,
    bot: Bot,
    settings: Settings,
) -> None:
    """Close the add-contact block lifecycle after a successful Mini App create (S60).

    Clears the add-contact flag, resets the обзвон tab block to blue, and
    re-renders the batch list so the main message leaves the «номер свободен»
    screen. Best-effort: the contact is already persisted, so a Redis failure
    here must not fail the request — it is logged (reaches the error topic) and
    `/start` fully recovers.
    """
    try:
        await session.save_adding_contact(telegram_id, False)
        await main_msg.sync_obzvon_anchor(telegram_id)
        batch = await session.get_batch(telegram_id)
        main_msg_id = await session.get_main_msg_id(telegram_id)
        if batch is not None and main_msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            # Language is already set by get_telegram_user (the webapp boundary)
            # from initData; this background render inherits that _lang_var via
            # the copied task context. Do NOT set _lang_var from call_state here.
            fire_and_forget_batch_render(
                bot,
                telegram_id,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
            )
    except RedisError:
        logger.exception(
            "add_contact_block_close_failed",
            telegram_id=telegram_id,
        )

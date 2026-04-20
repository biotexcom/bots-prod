"""Webapp contact creation endpoint — POST /api/webapp/contact."""

from __future__ import annotations

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    TelegramUser,
)
from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import ContactCreator

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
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
        contact_id = await contact_creator.create_contact(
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

    logger.info("contact_created", contact_id=contact_id, user_id=user.id)
    return {"contact_id": contact_id}

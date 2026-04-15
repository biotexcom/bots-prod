"""Webapp contact creation endpoint — POST /api/webapp/contact."""

from __future__ import annotations

import asyncio

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    TelegramUser,
)
from call_bot.errors import NoEmailError, PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import ContactCreator, DispositionReporter
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)

_pending_reports: set[asyncio.Task[None]] = set()


def _on_report_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log errors."""
    _pending_reports.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    if isinstance(exc, NoEmailError):
        logger.error("sheets_no_email", task_name=task.get_name())
    else:
        logger.error(
            "manual_add_report_failed",
            task_name=task.get_name(),
            exc_info=exc,
        )


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
    sheets_reporter: FromDishka[DispositionReporter] = ...,  # type: ignore[assignment]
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

    # Set language for bilingual sheet names (create_task copies context)
    _lang_var.set(user.language_code or "ru")

    # Background: write to Потенциальные sheet (fire-and-forget)
    primary = next((p for p in body.phones if p.is_primary), body.phones[0])
    task = asyncio.create_task(
        sheets_reporter.report_manual_add(
            telegram_id=user.id,
            name=body.name,
            phone=primary.phone,
            city=body.city.value if body.city else None,
            age=body.age,
            height=body.height,
            weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type.value if body.blood_type else None,
        ),
        name=f"manual-add-report-{contact_id}",
    )
    _pending_reports.add(task)
    task.add_done_callback(_on_report_done)

    return {"contact_id": contact_id}

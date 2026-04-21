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
from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import ContactCreator
from libs.telegram.protocols import PotentialTopicEnsurer
from selection.errors import TopicCreationError

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)

# Strong-reference set for fire-and-forget topic-ensure tasks
# (async-python-patterns: "No Fire-and-Forget Tasks").
_pending_topic_tasks: set[asyncio.Task[int]] = set()


def _on_topic_task_done(task: asyncio.Task[int]) -> None:
    _pending_topic_tasks.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    if isinstance(exc, TopicCreationError):
        logger.warning("topic_create_deferred_webapp", error=str(exc))
        return
    logger.error("topic_create_background_error", exc_info=exc)


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
    potential_topic: FromDishka[PotentialTopicEnsurer] = ...,  # type: ignore[assignment]
) -> dict[str, int]:
    """Create a new contact assigned to the authenticated trainee.

    Phase S1b: manually_added contacts enter the '⭐ Потенциальные' pipeline.
    Topic creation is kicked off as a background task so the endpoint returns
    fast; failures land in the logs, not the client response.
    """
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

    # Phase S1b: fire-and-forget topic ensure for manually_added pipeline entry.
    task = asyncio.create_task(
        potential_topic.ensure_potential_topic(user.id),
        name=f"ensure-potential-topic-{user.id}",
    )
    _pending_topic_tasks.add(task)
    task.add_done_callback(_on_topic_task_done)

    return {"contact_id": contact_id}

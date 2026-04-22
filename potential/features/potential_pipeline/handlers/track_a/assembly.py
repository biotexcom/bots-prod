"""Track A router assembly -- wired from main.py lifespan after container ready."""

from __future__ import annotations

import structlog
from aiogram import Bot, Dispatcher
from dishka import AsyncContainer

from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    build_router as build_coke_start_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    build_router as build_coke_stop_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    build_router as build_period_cancel_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (  # noqa: E501
    build_router as build_period_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
    build_router as build_period_waiting_router,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    create_period_sub_card_router,
)
from potential.services.period_service import PeriodService
from potential.services.protocols import CardFetcher, LLMNormalizer

logger = structlog.get_logger(__name__)


async def wire_track_a(dp: Dispatcher, container: AsyncContainer) -> None:
    """Resolve APP-scope services once + register all Track A sub-routers.

    Called from main.py lifespan AFTER the container is fully initialized.
    Uses a single APP-scope request to resolve services, then closes -- the
    resolved services are APP-scope singletons so they outlive the request.
    """
    async with container() as request:
        bot = await request.get(Bot)
        llm = await request.get(LLMNormalizer)
        period_service = await request.get(PeriodService)
        card_fetcher = await request.get(CardFetcher)

    # Sub-card single-event buttons (back, finish_coke) -- use @inject directly.
    dp.include_router(create_period_sub_card_router())

    # Flow routers -- closures capture APP-scope services.
    dp.include_router(
        build_coke_start_router(
            transition=period_service,
            card_fetcher=card_fetcher,
        ),
    )
    dp.include_router(
        build_period_reschedule_router(
            reschedule=period_service,
            card_fetcher=card_fetcher,
        ),
    )
    dp.include_router(
        build_period_cancel_router(
            bot=bot,
            canceller=period_service,
            card_fetcher=card_fetcher,
            llm=llm,
        ),
    )
    dp.include_router(
        build_coke_stop_router(
            bot=bot,
            stopper=period_service,
            card_fetcher=card_fetcher,
            llm=llm,
        ),
    )
    # period_waiting: entered explicitly via enter_period_picker; still need its
    # router for the calendar/select/cancel handlers.
    dp.include_router(
        build_period_waiting_router(
            saver=period_service,
            card_fetcher=card_fetcher,
        ),
    )
    logger.info("track_a_routers_wired")

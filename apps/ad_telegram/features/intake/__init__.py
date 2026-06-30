"""ad-intake public feature — setup() discovered by auto_discover."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router
from aiogram.fsm.storage.base import BaseStorage

from apps.ad_telegram.features.intake.handlers import register_all
from apps.ad_telegram.features.intake.states import AdIntakeSG
from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession
from libs.telegram.filters import NotManagerFilter, PrivateChatFilter

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware.dialog.content_filter import ContentFilterMiddleware

_TEXT_STATES = (
    AdIntakeSG.waiting_name,
    AdIntakeSG.waiting_age,
    AdIntakeSG.waiting_phone,
    AdIntakeSG.editing_name,
    AdIntakeSG.editing_age,
    AdIntakeSG.editing_phone,
)


async def setup(
    container: AsyncContainer,
    content_mw: ContentFilterMiddleware | None = None,
) -> Router:
    from aiogram import Bot

    router = Router(name="ad_intake")

    # PUBLIC surface: NO ManagerAccessMiddleware. Inverse gate at highest priority.
    not_manager = NotManagerFilter()
    private = PrivateChatFilter()
    router.message.filter(private, not_manager)
    router.callback_query.filter(private, not_manager)

    if content_mw is not None:
        from libs.middleware.dialog.content_filter import ContentRule
        from libs.templates.content_filter import ContentFilterTemplates

        for st in _TEXT_STATES:
            assert st.state is not None
            content_mw.register(
                st.state,
                ContentRule(
                    allowed=frozenset({"text"}),
                    error_msg=ContentFilterTemplates.send_text_formal,
                ),
            )
        assert AdIntakeSG.waiting_confirm.state is not None
        content_mw.register(
            AdIntakeSG.waiting_confirm.state,
            ContentRule(
                allowed=frozenset(),
                error_msg=ContentFilterTemplates.use_menu_buttons,
            ),
        )
        # AdIntakeSG.done: block EVERY content type (text, photo, video, …) and
        # reply with the post-submit hint. The global ContentFilterMiddleware
        # already auto-deletes both the reply and the user's message after 3s,
        # so a single rule covers all post-submit spam — no handler needed.
        from apps.ad_telegram.features.intake.templates import AdIntakeTemplates

        assert AdIntakeSG.done.state is not None
        content_mw.register(
            AdIntakeSG.done.state,
            ContentRule(
                allowed=frozenset(),
                error_msg=AdIntakeTemplates.post_submit_hint,
            ),
        )

    bot = await container.get(Bot)
    storage = await container.get(BaseStorage)
    session = await container.get(RedisAdSession)
    register_all(router, bot=bot, storage=storage, session=session)
    return router

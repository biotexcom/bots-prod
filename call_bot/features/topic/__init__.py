"""Topic feature — owner menu in forum topic."""

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError

from call_bot.features.topic.handlers import register_all
from call_bot.features.topic.provide_menu import provide_menu
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import (
    GetEmailTemplates,
    GetIdTemplates,
    GetPassportTemplates,
    GetPasswordTemplates,
    GetPseudonymTemplates,
    GetSipTemplates,
    MenuTemplates,
    UploadTemplates,
)
from call_bot.templates.bot_description import CallBotDescriptionTemplates
from libs.bot_info import setup_bot_info
from libs.config import get_settings
from libs.middleware import ContentFilterMiddleware, ContentRule
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    settings = get_settings()
    assert settings.call.topic_group_id is not None
    assert settings.call.topic_thread_id is not None
    router = Router(name="call_topic")
    topic_mw = TopicAccessMiddleware(
        group_id=settings.call.topic_group_id,
        thread_id=settings.call.topic_thread_id,
        allowed_roles=frozenset({ManagerRole.OWNER}),
        no_access_text=MenuTemplates.no_access,
    )
    router.message.outer_middleware(topic_mw)
    router.callback_query.outer_middleware(topic_mw)

    # Content filter: FSM-based rules for each waiting state
    fsm_states = [
        TopicSG.waiting_csv,
        TopicSG.waiting_manager_id,
        TopicSG.waiting_passport_photo,
        TopicSG.waiting_pseudonym,
        TopicSG.waiting_email,
        TopicSG.waiting_password,
        TopicSG.waiting_sip,
    ]
    rules = [
        ContentRule(frozenset({"document"}), UploadTemplates.send_csv_file()),
        ContentRule(frozenset({"text"}), GetIdTemplates.send_text()),
        ContentRule(
            frozenset({"photo", "document"}), GetPassportTemplates.send_photo(),
        ),
        ContentRule(frozenset({"text"}), GetPseudonymTemplates.send_text()),
        ContentRule(frozenset({"text"}), GetEmailTemplates.send_text()),
        ContentRule(frozenset({"text"}), GetPasswordTemplates.send_text()),
        ContentRule(frozenset({"text"}), GetSipTemplates.send_text()),
    ]
    content_rules: dict[str, ContentRule] = {}
    for fsm_state, rule in zip(fsm_states, rules, strict=True):
        state_str = fsm_state.state
        assert state_str is not None
        content_rules[state_str] = rule
    content_mw = ContentFilterMiddleware(
        default_msg=MenuTemplates.use_menu_buttons(),
        rules=content_rules,
    )
    router.message.outer_middleware(content_mw)

    register_all(router)

    # --- Lifecycle ---
    menu_msg_id: int | None = None

    @router.startup()
    async def on_startup(bot: Bot, **_: object) -> None:
        nonlocal menu_msg_id
        t = CallBotDescriptionTemplates
        await setup_bot_info(
            bot,
            name=t.bot_name(),
            description_ru=t.description_ru(),
            description_uz=t.description_uz(),
            short_description_ru=t.short_description_ru(),
            short_description_uz=t.short_description_uz(),
        )
        logger.info("bot_info_set")
        menu_msg_id = await provide_menu(bot)
        logger.info("topic_startup_complete", menu_msg_id=menu_msg_id)

    @router.shutdown()
    async def on_shutdown(bot: Bot, **_: object) -> None:
        if not menu_msg_id or not settings.call.topic_group_id:
            return
        try:
            await bot.delete_message(settings.call.topic_group_id, menu_msg_id)
            logger.info("menu_message_deleted", msg_id=menu_msg_id)
        except TelegramAPIError:
            logger.debug("menu_message_delete_failed", msg_id=menu_msg_id)
        except Exception:
            logger.exception("topic_shutdown_error")

    return router

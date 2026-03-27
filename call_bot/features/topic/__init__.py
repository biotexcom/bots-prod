"""Topic feature — owner menu in forum topic."""

import structlog
from aiogram import Router

from call_bot.features.topic.handlers import register_all
from call_bot.features.topic.menu import build_menu_keyboard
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
from libs.common.provide_menu import register_menu_hooks
from libs.config import get_settings
from libs.middleware import ContentFilterMiddleware, ContentRule
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole
from libs.templates.topic import TopicTemplates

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
        no_access_text=TopicTemplates.no_access,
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
            frozenset({"photo", "document"}),
            GetPassportTemplates.send_photo(),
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
        default_msg=TopicTemplates.use_menu_buttons(),
        rules=content_rules,
    )
    router.message.outer_middleware(content_mw)

    register_all(router)

    # --- Lifecycle ---
    register_menu_hooks(
        router,
        group_id=settings.call.topic_group_id,
        thread_id=settings.call.topic_thread_id,
        header=MenuTemplates.menu_header(),
        keyboard=build_menu_keyboard(),
        log_prefix="call",
    )

    return router

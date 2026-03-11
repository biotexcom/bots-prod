"""Topic feature — owner menu in forum topic."""

from aiogram import Router

from call_bot.features.topic.handlers import register_all
from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import (
    GetEmailTemplates,
    GetIdTemplates,
    GetPassportTemplates,
    GetPasswordTemplates,
    GetPseudonymTemplates,
    MenuTemplates,
    UploadTemplates,
)
from libs.middleware import ContentFilterMiddleware, ContentRule


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    router = Router(name="topic")
    router.message.outer_middleware(TopicAccessMiddleware())
    router.callback_query.outer_middleware(TopicAccessMiddleware())

    # Content filter: FSM-based rules for each waiting state
    states = [
        TopicSG.waiting_csv,
        TopicSG.waiting_manager_id,
        TopicSG.waiting_passport_photo,
        TopicSG.waiting_pseudonym,
        TopicSG.waiting_email,
        TopicSG.waiting_password,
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
    ]
    content_rules: dict[str, ContentRule] = {}
    for sg_state, rule in zip(states, rules, strict=True):
        state_str = sg_state.state
        assert state_str is not None
        content_rules[state_str] = rule
    content_mw = ContentFilterMiddleware(
        default_msg=MenuTemplates.use_menu_buttons(),
        rules=content_rules,
    )
    router.message.outer_middleware(content_mw)

    register_all(router)
    return router

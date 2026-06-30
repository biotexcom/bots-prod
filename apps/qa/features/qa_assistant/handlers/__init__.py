from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.qa.features.qa_assistant.handlers.handler import create_qa_router
from apps.qa.features.qa_assistant.handlers.report_handler import create_report_router

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


def register_all(
    parent: Router,
    content_mw: ContentFilterMiddleware | None = None,
) -> None:
    if content_mw is not None:
        from apps.qa.features.qa_assistant.states import QASg
        from libs.middleware.dialog.content_filter import ContentRule
        from libs.templates.content_filter import ContentFilterTemplates

        state_str = QASg.waiting_question.state
        assert state_str is not None
        content_mw.register(
            state_str,
            ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text,
            ),
        )
        response_state = QASg.waiting_response.state
        assert response_state is not None
        content_mw.register(
            response_state,
            ContentRule(
                allowed=frozenset(),
                error_msg=ContentFilterTemplates.translation_in_progress,
            ),
        )

    # Report router FIRST: its callback handlers (repopen / rep:*) must match
    # before the question text handler. Callback-only — registers no content-state.
    parent.include_router(create_report_router())
    parent.include_router(create_qa_router())

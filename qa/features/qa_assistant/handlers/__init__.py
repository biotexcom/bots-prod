from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from qa.features.qa_assistant.handlers.handler import create_qa_router

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


def register_all(
    parent: Router,
    content_mw: ContentFilterMiddleware | None = None,
) -> None:
    if content_mw is not None:
        from libs.middleware.dialog.content_filter import ContentRule
        from libs.templates.content_filter import ContentFilterTemplates
        from qa.features.qa_assistant.states import QASg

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

    parent.include_router(create_qa_router())

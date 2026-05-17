"""Tests for S26 success popup text after archive/return actions.

Covers:
  * popup_returned_to_queue() is set on callback_answer after successful return.
  * popup_archived() is set on callback_answer after successful archive.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from potential.features.potential_pipeline.handlers.archive.archive_flow import (
    _archive_and_render,
)
from potential.features.potential_pipeline.handlers.callback.return_flow import (
    _return_and_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _mock_list_fetcher() -> AsyncMock:
    f = AsyncMock()
    page = MagicMock()
    page.page = 1
    page.total_pages = 1
    f.fetch_page = AsyncMock(return_value=page)
    return f


def _mock_session() -> AsyncMock:
    s = AsyncMock()
    s.get_ui_state = AsyncMock(return_value={"page": 1, "filter": None})
    s.save_ui_state = AsyncMock()
    return s


class TestReturnSuccessPopup:
    async def test_popup_text_set_after_successful_return(self) -> None:
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(return_value=999)
        callback_answer = MagicMock()
        callback_answer.text = None

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.fire_and_forget_list_render",
            ),
        ):
            await _return_and_render(
                callback_answer=callback_answer,
                bot=MagicMock(),
                redis=MagicMock(),
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Передумала",
                short_uz="Boshqa fikr",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
                full_ru="Передумала",
                full_uz="Boshqa fikr",
            )

        expected = MainCardTemplates.popup_returned_to_queue()
        assert callback_answer.text == expected

    async def test_popup_not_set_on_write_error(self) -> None:
        from potential.errors import CallbackQueueWriteError

        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(
            side_effect=CallbackQueueWriteError("failed")
        )
        callback_answer = MagicMock()
        callback_answer.text = None

        with (
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ),
            patch(
                "potential.features.potential_pipeline.handlers.callback."
                "return_flow.fire_and_forget_list_render",
            ),
        ):
            await _return_and_render(
                callback_answer=callback_answer,
                bot=MagicMock(),
                redis=MagicMock(),
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Передумала",
                short_uz="Boshqa fikr",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
            )

        # On error, text is set to the failure popup, not the success popup
        assert callback_answer.text != MainCardTemplates.popup_returned_to_queue()


class TestArchiveSuccessPopup:
    async def test_popup_text_set_after_successful_archive(self) -> None:
        archiver = AsyncMock()
        archiver.archive_contact = AsyncMock()
        callback_answer = MagicMock()
        callback_answer.text = None
        settings = MagicMock()
        settings.call = MagicMock()
        settings.call.webapp_url = "https://example.com"

        with (
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow.fire_and_forget_list_render",
            ),
        ):
            await _archive_and_render(
                callback_answer=callback_answer,
                bot=MagicMock(),
                archiver=archiver,
                card_fetcher=AsyncMock(),
                settings=settings,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Отменила",
                short_uz="Bekor qildi",
                criteria_matched=[],
                original_lang="ru",
                normalized_by_llm=False,
                full_ru="Отменила укол",
                full_uz="Ukol bekor qilindi",
            )

        expected = MainCardTemplates.popup_archived()
        assert callback_answer.text == expected

    async def test_popup_not_set_on_archive_write_error(self) -> None:
        from potential.errors import ArchiveWriteError

        archiver = AsyncMock()
        archiver.archive_contact = AsyncMock(
            side_effect=ArchiveWriteError("failed")
        )
        callback_answer = MagicMock()
        callback_answer.text = None
        settings = MagicMock()
        settings.call = MagicMock()
        settings.call.webapp_url = "https://example.com"

        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

        with (
            patch(
                "potential.features.potential_pipeline.handlers.archive."
                "archive_flow.fire_and_forget_card_render",
            ),
        ):
            await _archive_and_render(
                callback_answer=callback_answer,
                bot=MagicMock(),
                archiver=archiver,
                card_fetcher=card_fetcher,
                settings=settings,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                short_ru="Отменила",
                short_uz="Bekor qildi",
                criteria_matched=[],
                original_lang="ru",
                normalized_by_llm=False,
            )

        # On archive error, the save-failed popup is set, not the success popup
        assert callback_answer.text != MainCardTemplates.popup_archived()

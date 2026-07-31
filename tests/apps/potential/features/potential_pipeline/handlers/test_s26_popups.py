"""Bug 7: the success/failure popup is answered explicitly (show_alert) BEFORE
the source confirmation card is deleted and the list reposted.

`_return_and_render` / `_archive_and_render` now take `cb` + `delete_ids`:
they `await cb.answer(text, show_alert=False)` while the confirmation card still
exists, then `callback_answer.disable()` (suppress the deferred duplicate),
then delete + repost. A deferred answer would be dropped once the source
message is gone.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (
    _archive_and_render,
)
from apps.potential.features.potential_pipeline.handlers.callback.return_flow import (
    _return_and_render,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.core.config import CallBotConfig, Settings

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _mock_list_fetcher() -> AsyncMock:
    f = AsyncMock()
    page = MagicMock()
    page.page = 1
    page.total_pages = 1
    page.rows = (MagicMock(unseen_lab_msgs=0, unseen_doctor_msgs=0),)
    f.fetch_page = AsyncMock(return_value=page)
    return f


def _mock_session() -> AsyncMock:
    s = AsyncMock()
    s.get_ui_state = AsyncMock(
        return_value={
            "page": 1,
            "filter": None,
            "opened_contact_id": None,
            "search_query": None,
            "sub_filter": None,
            "current_screen": None,
        }
    )
    s.save_ui_state = AsyncMock()
    return s


def _mock_card_fetcher() -> AsyncMock:
    fetcher = AsyncMock()
    fetcher.fetch_card = AsyncMock(return_value=MagicMock())
    return fetcher


def _settings() -> Settings:
    return Settings(call=CallBotConfig(webapp_url="https://example.test"))


class TestReturnSuccessPopup:
    async def test_answers_alert_before_repost_on_success(self) -> None:
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(return_value=999)
        callback_answer = MagicMock()
        cb = AsyncMock()

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ),
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ),
        ):
            await _return_and_render(
                cb=cb,
                callback_answer=callback_answer,
                bot=AsyncMock(),
                redis=MagicMock(),
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                card_fetcher=_mock_card_fetcher(),
                settings=_settings(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
                full_ru="Передумала",
                full_uz="Boshqa fikr",
                delete_ids=[101, 102],
            )

        cb.answer.assert_awaited_once_with(
            MainCardTemplates.popup_returned_to_queue(), show_alert=False
        )
        callback_answer.disable.assert_called_once()

    async def test_answers_failure_popup_on_write_error(self) -> None:
        from apps.potential.errors import CallbackQueueWriteError

        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(
            side_effect=CallbackQueueWriteError("failed")
        )
        callback_answer = MagicMock()
        cb = AsyncMock()

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ),
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ) as repost,
        ):
            await _return_and_render(
                cb=cb,
                callback_answer=callback_answer,
                bot=AsyncMock(),
                redis=MagicMock(),
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                card_fetcher=_mock_card_fetcher(),
                settings=_settings(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
                delete_ids=[101],
            )

        cb.answer.assert_awaited_once_with(
            MainCardTemplates.popup_save_failed_retry(), show_alert=False
        )
        callback_answer.disable.assert_called_once()
        repost.assert_not_called()


class TestArchiveSuccessPopup:
    async def test_answers_alert_before_repost_on_success(self) -> None:
        archiver = AsyncMock()
        archiver.archive_contact = AsyncMock()
        callback_answer = MagicMock()
        cb = AsyncMock()
        settings = MagicMock()
        settings.call = MagicMock()
        settings.call.webapp_url = "https://example.com"

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.archive."
                "archive_flow.repost_list_fresh",
            ),
        ):
            await _archive_and_render(
                cb=cb,
                callback_answer=callback_answer,
                bot=AsyncMock(),
                archiver=archiver,
                card_fetcher=AsyncMock(),
                settings=settings,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                criteria_matched=[],
                original_lang="ru",
                normalized_by_llm=False,
                full_ru="Отменила укол",
                full_uz="Ukol bekor qilindi",
                delete_ids=[101, 102],
            )

        cb.answer.assert_awaited_once_with(
            MainCardTemplates.popup_archived(), show_alert=False
        )
        callback_answer.disable.assert_called_once()

    async def test_answers_failure_popup_on_write_error(self) -> None:
        from apps.potential.errors import ArchiveWriteError

        archiver = AsyncMock()
        archiver.archive_contact = AsyncMock(side_effect=ArchiveWriteError("failed"))
        callback_answer = MagicMock()
        cb = AsyncMock()
        settings = MagicMock()
        settings.call = MagicMock()
        settings.call.webapp_url = "https://example.com"

        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.archive."
                "archive_flow.repost_list_fresh",
            ) as repost,
            patch(
                "apps.potential.features.potential_pipeline.handlers.archive."
                "archive_flow.fire_and_forget_card_render",
            ),
        ):
            await _archive_and_render(
                cb=cb,
                callback_answer=callback_answer,
                bot=AsyncMock(),
                archiver=archiver,
                card_fetcher=card_fetcher,
                settings=settings,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                criteria_matched=[],
                original_lang="ru",
                normalized_by_llm=False,
                delete_ids=[101],
            )

        cb.answer.assert_awaited_once_with(
            MainCardTemplates.popup_save_failed_retry(), show_alert=False
        )
        callback_answer.disable.assert_called_once()
        repost.assert_not_called()

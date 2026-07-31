"""Unit tests for callback return_flow (S17b rewrite).

Covers:
  * 3-button preconfirm keyboard (always 3 buttons, colored).
  * enter_return_flow with/without negative event.
  * Callback data budget ≤ 64 bytes.
  * _return_and_render success + failure paths.
  * Router shape.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from redis.exceptions import RedisError

from apps.potential.errors import CallbackAlreadyReturned, CallbackQueueWriteError
from apps.potential.features.potential_pipeline.handlers.callback.return_flow import (
    CallbackFlowSG,
    ReturnConfirmAction,
    ReturnConfirmCb,
    ReturnReason,
    ReturnReasonCb,
    _return_and_render,
    build_return_preconfirm_keyboard,
    create_callback_flow_router,
    enter_return_flow,
)
from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from libs.core.config import CallBotConfig, Settings


def _settings() -> Settings:
    return Settings(call=CallBotConfig(webapp_url="https://example.test"))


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


def _neg_event(
    *,
    eid: int = 1,
    event_type: EventType = EventType.DIF_SKIPPED,
    full_ru: str = "Передумала",
    full_uz: str = "Boshqa fikrga keldi",
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=_CID,
        event_type=event_type,
        payload={
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
        created_at=datetime(2026, 5, 1, 10, 0, 0),
        created_by=_TG_ID,
    )


@pytest.fixture
def state() -> AsyncMock:
    s = AsyncMock()
    s.clear = AsyncMock()
    s.set_state = AsyncMock()
    s.update_data = AsyncMock()
    s.get_data = AsyncMock(return_value={})
    return s


@pytest.fixture
def callback() -> MagicMock:
    msg = MagicMock(message_id=_MSG_ID, message_thread_id=None)
    user = MagicMock(id=_TG_ID)
    cb = MagicMock(from_user=user, message=msg)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    return cb


# ---- keyboard builder ---------------------------------------------------


class TestBuildReturnPreconfirmKeyboard:
    def test_always_3_buttons(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=False)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 3

    def test_2_row_layout(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=True)
        assert len(kb.inline_keyboard) == 2
        assert len(kb.inline_keyboard[0]) == 2
        assert len(kb.inline_keyboard[1]) == 1

    def test_ready_blue_when_has_negative_event(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=True)
        ready_btn = kb.inline_keyboard[0][0]
        assert ready_btn.style is None or ready_btn.style != "danger"

    def test_ready_red_when_no_negative_event(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=False)
        ready_btn = kb.inline_keyboard[0][0]
        assert ready_btn.style == "danger"

    def test_custom_always_blue(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=False)
        custom_btn = kb.inline_keyboard[0][1]
        assert custom_btn.style is None or custom_btn.style != "danger"

    def test_back_always_blue(self) -> None:
        kb = build_return_preconfirm_keyboard(has_negative_event=False)
        back_btn = kb.inline_keyboard[1][0]
        assert back_btn.style is None or back_btn.style != "danger"


# ---- callback data budget ------------------------------------------------


class TestCallbackDataBudget:
    def test_return_reason_cb_under_64_bytes(self) -> None:
        for reason in ReturnReason:
            cb = ReturnReasonCb(reason=reason)
            assert len(cb.pack().encode("utf-8")) <= 64, f"{reason} exceeds 64B"

    def test_return_confirm_cb_under_64_bytes(self) -> None:
        for action in ReturnConfirmAction:
            cb = ReturnConfirmCb(action=action)
            assert len(cb.pack().encode("utf-8")) <= 64, f"{action} exceeds 64B"


# ---- enter_return_flow ---------------------------------------------------


class TestEnterReturnFlow:
    async def test_with_negative_event_shows_step0(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        history = [_neg_event(eid=99)]
        with patch(
            "apps.potential.features.potential_pipeline.handlers.callback."
            "return_flow._build_header",
            return_value="<b>Header</b>",
        ):
            await enter_return_flow(
                callback,
                state,
                card=MagicMock(
                    contact=MagicMock(id=_CID),
                    events=history,
                    phones=[],
                    period=MagicMock(),
                    coke=MagicMock(),
                    track_c=MagicMock(),
                    track_d=MagicMock(),
                ),
            )
        state.set_state.assert_awaited_once_with(CallbackFlowSG.step0_suggestions)
        kw = state.update_data.await_args.kwargs
        assert kw["contact_id"] == _CID
        assert kw["has_negative_event"] is True
        assert kw["neg_reason_ru"] == "Передумала"

    async def test_without_negative_event_shows_step0(
        self,
        callback: MagicMock,
        state: AsyncMock,
    ) -> None:
        with patch(
            "apps.potential.features.potential_pipeline.handlers.callback."
            "return_flow._build_header",
            return_value="<b>Header</b>",
        ):
            await enter_return_flow(
                callback,
                state,
                card=MagicMock(
                    contact=MagicMock(id=_CID),
                    events=[],
                    phones=[],
                    period=MagicMock(),
                    coke=MagicMock(),
                    track_c=MagicMock(),
                    track_d=MagicMock(),
                ),
            )
        state.set_state.assert_awaited_once_with(CallbackFlowSG.step0_suggestions)
        kw = state.update_data.await_args.kwargs
        assert kw["has_negative_event"] is False
        assert kw["neg_reason_ru"] == ""


# ---- router shape --------------------------------------------------------


class TestRouterShape:
    def test_router_has_name(self) -> None:
        router = create_callback_flow_router()
        assert router.name == "callback_flow"


# ---- _return_and_render success + failure paths --------------------------


class TestReturnAndRender:
    async def test_success_writes_then_renders_list(self) -> None:
        bot = MagicMock()
        bot.edit_message_text = AsyncMock()
        redis = MagicMock()
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(return_value=999)
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ) as cleanup,
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ) as fnf,
        ):
            await _return_and_render(
                cb=AsyncMock(),
                callback_answer=MagicMock(),
                bot=bot,
                redis=redis,
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                card_fetcher=card_fetcher,
                settings=_settings(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="negative_event",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
                delete_ids=[],
            )

        queue_returner.return_to_queue.assert_awaited_once()
        cleanup.assert_awaited_once_with(redis, _CID)
        fnf.assert_called_once()

    async def test_save_failed_skips_confirm(self) -> None:
        bot = MagicMock()
        redis = MagicMock()
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(
            side_effect=CallbackQueueWriteError("txn failed"),
        )
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ) as cleanup,
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ) as fnf,
        ):
            await _return_and_render(
                cb=AsyncMock(),
                callback_answer=MagicMock(),
                bot=bot,
                redis=redis,
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                card_fetcher=card_fetcher,
                settings=_settings(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="manager_custom",
                original_lang="ru",
                normalized_by_llm=True,
                previous_event_id=None,
                delete_ids=[],
            )

        cleanup.assert_not_awaited()
        fnf.assert_not_called()

    async def test_cleanup_called_after_txn_only(self) -> None:
        call_order: list[str] = []

        async def fake_return(**_: Any) -> int:
            call_order.append("txn")
            return 1

        async def fake_cleanup(*_: Any, **__: Any) -> int:
            call_order.append("cleanup")
            return 0

        bot = MagicMock()
        redis = MagicMock()
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(side_effect=fake_return)
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new=fake_cleanup,
            ),
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ),
        ):
            await _return_and_render(
                cb=AsyncMock(),
                callback_answer=MagicMock(),
                bot=bot,
                redis=redis,
                queue_returner=queue_returner,
                session=_mock_session(),
                list_fetcher=_mock_list_fetcher(),
                main_msg=AsyncMock(),
                card_fetcher=card_fetcher,
                settings=_settings(),
                telegram_id=_TG_ID,
                contact_id=_CID,
                entry_msg_id=_MSG_ID,
                reason_code="manager_custom",
                original_lang="ru",
                normalized_by_llm=False,
                previous_event_id=None,
                delete_ids=[],
            )

        assert call_order == ["txn", "cleanup"]


class TestFailureTellsTheTruth:
    """LOCKED §16–§18: on ANY failure the screen must not act as if she moved."""

    @staticmethod
    def _deps(side_effect: Exception) -> dict[str, Any]:
        queue_returner = AsyncMock()
        queue_returner.return_to_queue = AsyncMock(side_effect=side_effect)
        card_fetcher = AsyncMock()
        card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())
        bot = MagicMock()
        bot.delete_messages = AsyncMock()
        return {
            "cb": AsyncMock(),
            "callback_answer": MagicMock(),
            "bot": bot,
            "redis": MagicMock(),
            "queue_returner": queue_returner,
            "session": _mock_session(),
            "list_fetcher": _mock_list_fetcher(),
            "main_msg": AsyncMock(),
            "card_fetcher": card_fetcher,
            "settings": _settings(),
            "telegram_id": _TG_ID,
            "contact_id": _CID,
            "entry_msg_id": _MSG_ID,
            "reason_code": "manager_custom",
            "original_lang": "ru",
            "normalized_by_llm": False,
            "previous_event_id": None,
            "delete_ids": [101, 102],
        }

    async def test_already_returned_keeps_every_screen_and_repaints_the_card(
        self,
    ) -> None:
        deps = self._deps(CallbackAlreadyReturned("already"))
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
            ) as cleanup,
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ) as repost,
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.fire_and_forget_card_render",
            ) as render,
        ):
            await _return_and_render(**deps)

        # The girl never moved: no batch strip, no list re-post, no deletions.
        cleanup.assert_not_awaited()
        repost.assert_not_called()
        deps["bot"].delete_messages.assert_not_called()
        render.assert_called_once()
        deps["cb"].answer.assert_awaited_once_with(
            CallbackFlowTemplates.popup_already_returned(), show_alert=False
        )

    async def test_a_write_error_repaints_the_card_too(self) -> None:
        deps = self._deps(CallbackQueueWriteError("txn failed"))
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.repost_list_fresh",
            ) as repost,
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.fire_and_forget_card_render",
            ) as render,
        ):
            await _return_and_render(**deps)

        repost.assert_not_called()
        render.assert_called_once()

    async def test_a_post_commit_failure_pages_the_error_topic(self) -> None:
        deps = self._deps(RuntimeError("unused"))
        deps["queue_returner"].return_to_queue = AsyncMock(return_value=999)

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.remove_contact_from_all_batches",
                new_callable=AsyncMock,
                side_effect=RedisError("redis down"),
            ),
            patch(
                "apps.potential.features.potential_pipeline.handlers.callback."
                "return_flow.logger"
            ) as log,
        ):
            await _return_and_render(**deps)

        # The DB write is committed — the handler returns cleanly and the
        # failure reaches the error topic instead of dying quietly.
        assert log.exception.call_args.args[0] == "return_post_commit_failed"

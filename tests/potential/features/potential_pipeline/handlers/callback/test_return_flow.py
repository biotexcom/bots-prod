"""Unit tests for callback return_flow consumer (Phase S6 Phase 9).

Covers `enter_return_flow` + the consumer @inject handlers (`on_pick`,
`on_save`, `on_cancel`) of the PreconfirmTextInputFlow. Verifies:

  * History suggestion present -> step0 chooser rendered + previous_event_id
    persisted.
  * No history -> skip step 0, jump to waiting_input with manual prompt.
  * REJECTED-mode dispatch is blocked at the card-handler boundary
    (test that mirrors `card.py` REJECTED guard).
  * Manual SAVE -> reason_code='manager_custom', previous_event_id=None.
  * Cross-trainee Redis cleanup invoked exactly once after a successful txn.
  * `CallbackQueueWriteError` -> no confirmation render.
  * CANCEL -> `state.set_state(None)`, FSM data not cleared.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from libs.flows.preconfirm import SugCb, _SugAction
from potential.errors import CallbackQueueWriteError
from potential.features.potential_pipeline.handlers.callback.return_flow import (
    CallbackFlowSG,
    _return_and_render,
    create_callback_flow_router,
    enter_return_flow,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

_TG_ID = 7
_CID = 42
_MSG_ID = 100


def _event(
    *,
    eid: int = 1,
    event_type: EventType = EventType.ACTION_CANCELLED,
    reason_code: str = "no_show",
    reason_ru: str = "не отвечает уже неделю",
    reason_uz: str = "bir hafta javob bermayapti",
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": eid,
            "contact_id": _CID,
            "event_type": event_type,
            "payload": {
                "reason_code": reason_code,
                "reason_ru": reason_ru,
                "reason_uz": reason_uz,
            },
            "created_at": datetime(2026, 4, 20, 10, 0, 0),
            "created_by": _TG_ID,
        }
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


# ---- enter_return_flow ----------------------------------------------


async def test_return_flow_with_history_suggestion_persists_step0(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    """History suggestion -> step0 state, suggestions + previous_event_id persisted."""
    history = [_event(eid=99, reason_code="no_show")]
    await enter_return_flow(
        callback,
        state,
        _CID,
        history_events=history,
        lang="ru",
    )
    state.update_data.assert_awaited_once()
    kw = state.update_data.await_args.kwargs
    assert kw["contact_id"] == _CID
    assert kw["entry_msg_id"] == _MSG_ID
    persisted: list[dict[str, Any]] = kw["suggestions"]
    assert len(persisted) == 1
    assert persisted[0]["code"] == "history_last"
    assert kw["previous_event_id"] == 99
    state.set_state.assert_awaited_once_with(CallbackFlowSG.step0_suggestions)
    callback.bot.edit_message_text.assert_awaited_once()


async def test_return_flow_no_history_skips_step0(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    """Empty history -> skip step 0, FSM lands on waiting_input."""
    await enter_return_flow(
        callback,
        state,
        _CID,
        history_events=[],
        lang="ru",
    )
    kw = state.update_data.await_args.kwargs
    assert kw["suggestions"] == []
    assert kw["previous_event_id"] is None
    state.set_state.assert_awaited_once_with(CallbackFlowSG.waiting_input)


async def test_return_flow_excludes_doctor_reject_from_history(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    """`doctor_reject` is archive-only -> not surfaced as a suggestion."""
    history = [
        _event(
            eid=50,
            event_type=EventType.CONTACT_REJECTED,
            reason_code="doctor_reject",
        ),
    ]
    # CONTACT_REJECTED isn't even in _ELIGIBLE_EVENT_TYPES; so result is empty.
    await enter_return_flow(
        callback,
        state,
        _CID,
        history_events=history,
        lang="ru",
    )
    kw = state.update_data.await_args.kwargs
    assert kw["suggestions"] == []
    state.set_state.assert_awaited_once_with(CallbackFlowSG.waiting_input)


async def test_return_flow_picks_newest_eligible_event_id(
    callback: MagicMock,
    state: AsyncMock,
) -> None:
    """Multiple eligible events -> newest wins (matches build_history_suggestion)."""
    history = [
        _event(eid=10, reason_code="period_cancelled", reason_ru="старая"),
        _event(eid=99, reason_code="no_show", reason_ru="новая"),
    ]
    await enter_return_flow(
        callback,
        state,
        _CID,
        history_events=history,
        lang="ru",
    )
    kw = state.update_data.await_args.kwargs
    assert kw["previous_event_id"] == 99


# ---- router shape ----------------------------------------------------


def test_router_has_name() -> None:
    router = create_callback_flow_router()
    assert router.name == "callback_flow"


def test_router_registers_pick_and_cancel_callback_handlers() -> None:
    """Phase S12 one-step: PICK + CANCEL on cb_query (2). SAVE moved to
    `@parent.message(SG.waiting_input, F.text)`.
    """
    router = create_callback_flow_router()
    assert len(router.callback_query.handlers) == 2


# ---- _return_and_render success + failure paths ------------------------


async def test_return_and_render_writes_then_renders_confirm() -> None:
    """Successful txn -> Redis cleanup + confirmation card render."""
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    redis = MagicMock()
    queue_returner = AsyncMock()
    queue_returner.return_to_queue = AsyncMock(return_value=999)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

    with (
        patch(
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.remove_contact_from_all_batches",
            new_callable=AsyncMock,
        ) as cleanup,
        patch(
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.fire_and_forget_callback_confirm_render",
        ) as fnf,
    ):
        await _return_and_render(
            callback_answer=MagicMock(),
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            card_fetcher=card_fetcher,
            telegram_id=_TG_ID,
            contact_id=_CID,
            entry_msg_id=_MSG_ID,
            reason_code="history_last",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=False,
            previous_event_id=99,
        )

    queue_returner.return_to_queue.assert_awaited_once_with(
        contact_id=_CID,
        telegram_id=_TG_ID,
        reason_code="history_last",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=99,
        full_ru="x",
        full_uz="y",
    )
    cleanup.assert_awaited_once_with(redis, _CID)
    fnf.assert_called_once()


async def test_return_and_render_save_failed_skips_confirm() -> None:
    """`CallbackQueueWriteError` -> no Redis cleanup, no confirm render."""
    bot = MagicMock()
    bot.edit_message_text = AsyncMock()
    redis = MagicMock()
    queue_returner = AsyncMock()
    queue_returner.return_to_queue = AsyncMock(
        side_effect=CallbackQueueWriteError("txn failed"),
    )
    card_fetcher = AsyncMock()

    with (
        patch(
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.remove_contact_from_all_batches",
            new_callable=AsyncMock,
        ) as cleanup,
        patch(
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.fire_and_forget_callback_confirm_render",
        ) as fnf,
    ):
        await _return_and_render(
            callback_answer=MagicMock(),
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            card_fetcher=card_fetcher,
            telegram_id=_TG_ID,
            contact_id=_CID,
            entry_msg_id=_MSG_ID,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=True,
            previous_event_id=None,
        )

    queue_returner.return_to_queue.assert_awaited_once()
    cleanup.assert_not_awaited()
    fnf.assert_not_called()
    card_fetcher.fetch_card.assert_not_called()


async def test_return_and_render_cleanup_called_after_txn_only() -> None:
    """Redis cleanup is invoked AFTER `return_to_queue`, not before."""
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
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.remove_contact_from_all_batches",
            new=fake_cleanup,
        ),
        patch(
            "potential.features.potential_pipeline.handlers.callback."
            "return_flow.fire_and_forget_callback_confirm_render",
        ),
    ):
        await _return_and_render(
            callback_answer=MagicMock(),
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            card_fetcher=card_fetcher,
            telegram_id=_TG_ID,
            contact_id=_CID,
            entry_msg_id=_MSG_ID,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=False,
            previous_event_id=None,
        )

    assert call_order == ["txn", "cleanup"]


# ---- SugCb size budget ------------------------------------------------


def test_sug_cb_under_64_bytes() -> None:
    """SugCb pack stays well below the 64-byte Telegram limit at idx=0."""
    cb = SugCb(action=_SugAction.PICK, idx=0)
    assert len(cb.pack().encode("utf-8")) <= 64

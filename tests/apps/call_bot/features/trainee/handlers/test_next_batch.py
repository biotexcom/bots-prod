"""Unit: the merged next_batch handler dispatches on the three list states."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.handlers.batch import handle_next_batch
from apps.call_bot.features.trainee.templates import BatchListTemplates
from apps.call_bot.models.batch_result import BatchResult
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import Disposition


class _Ans:
    text: str | None = None


@pytest.fixture
def deps() -> dict[str, Any]:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False  # unlocked → flow proceeds
    return {
        "bot": AsyncMock(),
        "telegram_id": 1,
        "callback_answer": _Ans(),
        "trainee_session": AsyncMock(),
        "call_state": AsyncMock(),
        "batch_service": AsyncMock(),
        "webapp_url": "http://x",
        "gate": gate,
    }


async def test_unprocessed_shows_toast_no_state_change(deps: dict[str, Any]) -> None:
    from structlog.testing import capture_logs

    deps["trainee_session"].get_batch.return_value = [11]
    deps["call_state"].get_batch_states.return_value = {11: ContactState()}  # no итог
    with capture_logs() as cap:
        await handle_next_batch(**deps)
    assert deps["callback_answer"].text == BatchListTemplates.must_process_all_first()
    deps["batch_service"].release_and_get_batch.assert_not_called()
    deps["batch_service"].load_batch.assert_not_called()
    # Part C: dedicated blocked event, releases nothing.
    evts = [e for e in cap if e["event"] == "next_batch_blocked"]
    assert len(evts) == 1
    assert evts[0]["telegram_id"] == 1


async def test_all_processed_releases_and_assigns_new(deps: dict[str, Any]) -> None:
    deps["trainee_session"].get_batch.return_value = [11]
    deps["call_state"].get_batch_states.return_value = {
        11: ContactState(disposition=Disposition.REJECTED.value)
    }
    deps["trainee_session"].get_last_contact_id.return_value = 5
    deps["batch_service"].release_and_get_batch.return_value = BatchResult(
        contacts=[], cursor=5
    )
    deps["trainee_session"].get_main_msg_id.return_value = None
    with pytest.MonkeyPatch.context() as mp:
        from apps.call_bot.services import batch_service as bsvc

        mp.setattr(
            bsvc.BatchService,
            "persist_batch_result",
            AsyncMock(return_value=([], frozenset())),
        )
        await handle_next_batch(**deps)
    deps["batch_service"].release_and_get_batch.assert_awaited_once()
    deps["call_state"].reset.assert_awaited_once()


async def test_empty_loads_then_toast_when_exhausted(deps: dict[str, Any]) -> None:
    deps["trainee_session"].get_batch.return_value = []
    deps["trainee_session"].get_last_contact_id.return_value = None
    deps["batch_service"].load_batch.side_effect = BatchExhaustedError
    await handle_next_batch(**deps)
    assert deps["callback_answer"].text == BatchListTemplates.batch_empty()
    deps["call_state"].reset.assert_not_called()  # load path does NOT reset states


async def test_release_renders_populated_new_batch(deps: dict[str, Any]) -> None:
    # The feature's actual point: after releasing a processed batch, the freshly
    # assigned NON-empty batch is rendered with its refetched states + fresh-ad
    # ids. The other tests use main_msg_id=None, so render_batch_list is never
    # invoked through the handler — a bug passing the wrong batch / omitting
    # fresh_ids would survive. This locks the render call.
    deps["trainee_session"].get_batch.return_value = [11]
    deps["call_state"].get_batch_states.side_effect = [
        {11: ContactState(disposition=Disposition.REJECTED.value)},  # guard check
        {21: ContactState(), 22: ContactState()},  # states for the new batch
    ]
    deps["trainee_session"].get_last_contact_id.return_value = 5
    deps["batch_service"].release_and_get_batch.return_value = BatchResult(
        contacts=[], cursor=9
    )
    deps["trainee_session"].get_main_msg_id.return_value = 777
    new_batch = [21, 22]
    fresh = frozenset({21})
    with pytest.MonkeyPatch.context() as mp:
        from apps.call_bot.features.trainee.handlers import batch as batch_mod
        from apps.call_bot.services import batch_service as bsvc

        mp.setattr(
            bsvc.BatchService,
            "persist_batch_result",
            AsyncMock(return_value=(new_batch, fresh)),
        )
        render_spy = AsyncMock()
        mp.setattr(batch_mod, "render_batch_list", render_spy)
        await handle_next_batch(**deps)
    render_spy.assert_awaited_once()
    call = render_spy.await_args
    assert call is not None
    assert call.args[2] == new_batch  # the freshly assigned batch is rendered
    assert call.args[4] == 777  # into the main message
    assert call.kwargs["fresh_ad_ids"] == fresh
    assert call.kwargs["webapp_url"] == "http://x"


async def test_empty_loads_renders_when_contacts_found(deps: dict[str, Any]) -> None:
    deps["trainee_session"].get_batch.return_value = []
    deps["trainee_session"].get_last_contact_id.return_value = None
    deps["batch_service"].load_batch.return_value = BatchResult(contacts=[], cursor=0)
    deps["trainee_session"].get_main_msg_id.return_value = None
    with pytest.MonkeyPatch.context() as mp:
        from apps.call_bot.services import batch_service as bsvc

        mp.setattr(
            bsvc.BatchService,
            "persist_batch_result",
            AsyncMock(return_value=([], frozenset())),
        )
        await handle_next_batch(**deps)
    deps["batch_service"].load_batch.assert_awaited_once()
    deps["call_state"].reset.assert_not_called()  # load path does NOT reset states

"""Unit tests for CallPollerService."""

import asyncio
import contextlib
from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.common.active_pollers import cancel_poller, get_active_pollers
from call_bot.errors import UnitalkError
from call_bot.services.call_poller import CallPollerService
from call_bot.webhook.models import HistoryCallEntry

type _MockDeps = tuple[AsyncMock, AsyncMock, MagicMock, MagicMock]

_SLEEP = "call_bot.services.call_poller.asyncio.sleep"
_BG = "call_bot.services.call_poller.get_bg_factory"
_NOTIFY = "call_bot.services.call_poller.notify_error_topic"
_MONOTONIC = "call_bot.services.call_poller.time.monotonic"


@pytest.fixture(autouse=True)
def _clean_pollers() -> Generator[None]:
    """Clean up active pollers between tests."""
    get_active_pollers().clear()
    yield
    # Cancel any leftover tasks
    for info in get_active_pollers().values():
        info.task.cancel()
    get_active_pollers().clear()


def _make_history_entry(
    *,
    state: str | None = "ANSWER",
    seconds_full_time: int = 30,
    seconds_talk: int = 20,
    meta: str = "1:100",
) -> HistoryCallEntry:
    return HistoryCallEntry.model_validate(
        {
            "id": 1,
            "state": state,
            "meta": meta,
            "to": ["+998901234567"],
            "secondsFullTime": seconds_full_time,
            "secondsTalk": seconds_talk,
            "date": "2026-03-08 12:00:00",
        }
    )


@pytest.fixture
def mock_deps() -> _MockDeps:
    history = AsyncMock()
    store = AsyncMock()
    store.has_result.return_value = False  # default: no webhook result yet
    settings = MagicMock()
    settings.call.topic_group_id = None
    settings.call.error_topic_id = None
    bot = MagicMock()
    return history, store, settings, bot


@pytest.fixture
def poller(
    mock_deps: _MockDeps,
) -> CallPollerService:
    history, store, settings, bot = mock_deps
    return CallPollerService(
        history=history,
        store=store,
        settings=settings,
        bot=bot,
    )


@pytest.mark.asyncio
async def test_poll_finds_final_result(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds ANSWER result and stores it."""
    history, store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    store.store_result.assert_awaited_once_with(
        telegram_id=100,
        contact_id=1,
        unitalk_state="ANSWER",
        seconds_talk=20,
    )


@pytest.mark.asyncio
async def test_poll_finds_noanswer_result(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds NOANSWER result and stores it."""
    history, store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="NOANSWER",
        seconds_full_time=15,
        seconds_talk=0,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    store.store_result.assert_awaited_once_with(
        telegram_id=100,
        contact_id=1,
        unitalk_state="NOANSWER",
        seconds_talk=0,
    )


@pytest.mark.asyncio
async def test_poll_skips_non_final(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller skips ringing (state=None) and waits for final."""
    history, store, _settings, _bot = mock_deps
    ringing = _make_history_entry(state=None, seconds_full_time=0)
    final = _make_history_entry(
        state="NOANSWER",
        seconds_full_time=15,
        seconds_talk=0,
    )
    history.get_call_history.side_effect = [[ringing], [final]]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0, 60.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2
    store.store_result.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_skips_in_progress_answer(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller skips ANSWER with seconds_full_time=0 (call in progress)."""
    history, _store, _settings, _bot = mock_deps
    in_progress = _make_history_entry(
        state="ANSWER",
        seconds_full_time=0,
        seconds_talk=0,
    )
    final = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.side_effect = [[in_progress], [final]]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0, 60.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2


@pytest.mark.asyncio
async def test_poll_skips_wrong_meta(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller ignores calls with different meta."""
    history, _store, _settings, _bot = mock_deps
    wrong_meta = _make_history_entry(meta="999:888")
    correct = _make_history_entry(meta="1:100")
    history.get_call_history.side_effect = [[wrong_meta], [correct]]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0, 60.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2


@pytest.mark.asyncio
async def test_poll_continues_on_history_error(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller continues polling after history API error."""
    history, store, _settings, _bot = mock_deps
    final = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.side_effect = [
        UnitalkError("API down"),
        [final],
    ]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_NOTIFY, new_callable=AsyncMock),
        patch(_MONOTONIC, side_effect=[0.0, 30.0, 60.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2
    store.store_result.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_triggers_bg_update(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller triggers bg.update() after storing result."""
    history, _store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_update = AsyncMock()
        mock_bg.return_value.bg.return_value.update = mock_update
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    mock_update.assert_awaited_once_with({})


@pytest.mark.asyncio
async def test_ensure_polling_launches_task(poller: CallPollerService) -> None:
    """ensure_polling creates a new task."""
    poller.ensure_polling(
        contact_id=1,
        phone="+998",
        telegram_id=100,
        call_initiated_at=1.0,
        lang="ru",
    )
    assert 1 in get_active_pollers()
    get_active_pollers()[1].task.cancel()


@pytest.mark.asyncio
async def test_ensure_polling_noop_if_exists(poller: CallPollerService) -> None:
    """ensure_polling does nothing if poller already running."""
    poller.ensure_polling(
        contact_id=1,
        phone="+998",
        telegram_id=100,
        call_initiated_at=1.0,
        lang="ru",
    )
    first_task = get_active_pollers()[1].task
    poller.ensure_polling(
        contact_id=1,
        phone="+998",
        telegram_id=100,
        call_initiated_at=1.0,
        lang="ru",
    )
    assert get_active_pollers()[1].task is first_task
    first_task.cancel()


@pytest.mark.asyncio
async def test_cancel_poller_removes_task(poller: CallPollerService) -> None:
    """cancel_poller cancels and removes task."""
    poller.ensure_polling(
        contact_id=1,
        phone="+998",
        telegram_id=100,
        call_initiated_at=1.0,
        lang="ru",
    )
    assert cancel_poller(1) is True
    assert 1 not in get_active_pollers()


def test_cancel_poller_nonexistent() -> None:
    """cancel_poller returns False for unknown contact."""
    assert cancel_poller(999) is False


@pytest.mark.asyncio
async def test_poll_notifies_error_topic_on_history_failure(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller calls notify_error_topic when history API fails."""
    history, _store, _settings, _bot = mock_deps
    final = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.side_effect = [
        UnitalkError("API down"),
        [final],
    ]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_NOTIFY, new_callable=AsyncMock) as mock_notify,
        patch(_MONOTONIC, side_effect=[0.0, 30.0, 60.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    mock_notify.assert_awaited_once()
    assert "contact_id=1" in mock_notify.call_args[0][2]


@pytest.mark.asyncio
async def test_poll_stores_before_bg_update(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """store_result is called before bg.update (order matters)."""
    history, store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]
    call_order: list[str] = []

    async def track_store(**_kwargs: object) -> None:
        call_order.append("store")

    async def track_update(_data: object) -> None:
        call_order.append("update")

    store.store_result.side_effect = track_store

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock(
            side_effect=track_update,
        )
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert call_order == ["store", "update"]


@pytest.mark.asyncio
async def test_poll_finds_correct_entry_among_multiple(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds correct entry when history returns multiple calls."""
    history, store, _settings, _bot = mock_deps
    wrong = _make_history_entry(meta="999:888", state="ANSWER")
    non_final = _make_history_entry(
        meta="1:100",
        state=None,
        seconds_full_time=0,
    )
    correct = _make_history_entry(
        meta="1:100",
        state="NOANSWER",
        seconds_full_time=15,
        seconds_talk=0,
    )
    # All three in a single response
    history.get_call_history.return_value = [wrong, non_final, correct]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    store.store_result.assert_awaited_once_with(
        telegram_id=100,
        contact_id=1,
        unitalk_state="NOANSWER",
        seconds_talk=0,
    )
    # Single history call — found result in first batch
    assert history.get_call_history.await_count == 1


@pytest.mark.asyncio
async def test_poller_done_callback_removes_from_registry(
    poller: CallPollerService,
) -> None:
    """Done callback removes finished task from registry."""
    from call_bot.common.active_pollers import poller_done_callback

    poller.ensure_polling(
        contact_id=1,
        phone="+998",
        telegram_id=100,
        call_initiated_at=1.0,
        lang="ru",
    )
    task = get_active_pollers()[1].task
    task.cancel()
    # Wait for task to finish
    with contextlib.suppress(asyncio.CancelledError):
        await task
    # Callback should have run and removed from registry
    poller_done_callback(task)
    assert 1 not in get_active_pollers()


@pytest.mark.asyncio
async def test_poll_exits_on_timeout(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits and notifies after _MAX_POLL_DURATION."""
    history, _store, _settings, _bot = mock_deps
    history.get_call_history.return_value = []  # never finds result

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_NOTIFY, new_callable=AsyncMock) as mock_notify,
        patch(_MONOTONIC) as mock_time,
    ):
        # First call: start time = 0. After sleep: 601 (exceeds 600).
        mock_time.side_effect = [0.0, 601.0]
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    # Should NOT have called history (timed out before poll)
    history.get_call_history.assert_not_awaited()
    # Should have notified error topic
    mock_notify.assert_awaited_once()
    assert "timeout" in mock_notify.call_args[0][2].lower()


@pytest.mark.asyncio
async def test_poll_exits_on_exact_timeout_boundary(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits at exactly _MAX_POLL_DURATION (>=, not >)."""
    history, _store, _settings, _bot = mock_deps
    history.get_call_history.return_value = []

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_NOTIFY, new_callable=AsyncMock) as mock_notify,
        patch(_MONOTONIC) as mock_time,
    ):
        # Exactly 600s elapsed — must still trigger timeout
        mock_time.side_effect = [0.0, 600.0]
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    history.get_call_history.assert_not_awaited()
    mock_notify.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_exits_when_webhook_delivered(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits early when webhook already stored result in Redis."""
    history, store, _settings, _bot = mock_deps
    store.has_result.return_value = True  # webhook already delivered

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG),
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),  # not timed out
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    # Should NOT have called history (webhook delivered first)
    history.get_call_history.assert_not_awaited()
    store.has_result.assert_awaited_once_with(100, 1)


@pytest.mark.asyncio
async def test_poll_sets_lang_before_bg_update(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller sets _lang_var before bg.update() for correct template language."""
    history, _store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]
    lang_at_update: list[str] = []

    async def capture_lang(_data: object) -> None:
        from libs.i18n import _lang_var

        lang_at_update.append(_lang_var.get())

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock(
            side_effect=capture_lang,
        )
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="uz",
        )

    assert lang_at_update == ["uz"]

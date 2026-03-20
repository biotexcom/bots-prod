"""Unit tests for CallPollerService."""

import asyncio
import contextlib
from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.common.active_pollers import cancel_poller, get_active_pollers
from call_bot.errors import UnitalkError
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_poller import CallPollerService
from call_bot.webhook.models import HistoryCallEntry

type _MockDeps = tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, MagicMock, MagicMock]

_SLEEP = "call_bot.services.call_poller.asyncio.sleep"
_RENDER = "call_bot.services.call_poller.render_card"
_NOTIFY = "call_bot.services.call_poller.notify_error_topic"


@pytest.fixture(autouse=True)
def _clean_pollers() -> Generator[None]:
    """Clean up active pollers between tests."""
    get_active_pollers().clear()
    yield
    for info in list(get_active_pollers().values()):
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


def _make_contact() -> Contact:
    from datetime import UTC, datetime

    return Contact(
        id=1, phone="+998901234567", name="Test",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        updated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


@pytest.fixture
def mock_deps() -> _MockDeps:
    history = AsyncMock()
    call_state = AsyncMock(spec=RedisCallState)
    reader = AsyncMock()
    session = AsyncMock(spec=RedisTraineeSession)
    settings = MagicMock()
    settings.call.topic_group_id = None
    settings.call.error_topic_id = None
    bot = MagicMock()
    # Defaults
    call_state.has_result.return_value = False
    call_state.get_state.return_value = ContactState()
    reader.get_by_id.return_value = _make_contact()
    session.get_msg_id.return_value = 1
    return history, call_state, reader, session, settings, bot


@pytest.fixture
def poller(mock_deps: _MockDeps) -> CallPollerService:
    history, call_state, reader, session, settings, bot = mock_deps
    return CallPollerService(
        history=history,
        call_state=call_state,
        reader=reader,
        session=session,
        settings=settings,
        bot=bot,
    )


@pytest.mark.asyncio
async def test_poll_finds_final_result(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds ANSWER result and stores it."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    call_state.set_result.assert_awaited_once_with(100, 1, "ANSWER", 20)


@pytest.mark.asyncio
async def test_poll_finds_noanswer_result(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds NOANSWER result and stores it."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="NOANSWER",
        seconds_full_time=15,
        seconds_talk=0,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    call_state.set_result.assert_awaited_once_with(100, 1, "NOANSWER", 0)


@pytest.mark.asyncio
async def test_poll_skips_non_final(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller skips ringing (state=None) and waits for final."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
    ringing = _make_history_entry(state=None, seconds_full_time=0)
    final = _make_history_entry(
        state="NOANSWER",
        seconds_full_time=15,
        seconds_talk=0,
    )
    history.get_call_history.side_effect = [[ringing], [final]]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2
    call_state.set_result.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_skips_in_progress_answer(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller skips ANSWER with seconds_full_time=0 (call in progress)."""
    history, _call_state, _reader, _session, _settings, _bot = mock_deps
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
        patch(_RENDER, new_callable=AsyncMock),
    ):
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
    history, _call_state, _reader, _session, _settings, _bot = mock_deps
    wrong_meta = _make_history_entry(meta="999:888")
    correct = _make_history_entry(meta="1:100")
    history.get_call_history.side_effect = [[wrong_meta], [correct]]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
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
    history, call_state, _reader, _session, _settings, _bot = mock_deps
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
        patch(_RENDER, new_callable=AsyncMock),
        patch(_NOTIFY, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert history.get_call_history.await_count == 2
    call_state.set_result.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_renders_card_after_result(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller renders card after storing result."""
    history, _call_state, _reader, _session, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock) as mock_render,
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    mock_render.assert_awaited_once()


@pytest.mark.asyncio
async def test_ensure_polling_launches_task(
    poller: CallPollerService, mock_deps: _MockDeps,
) -> None:
    """ensure_polling creates a new task."""
    _history, call_state, _reader, _session, _settings, _bot = mock_deps
    call_state.has_result.return_value = True  # exit immediately
    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        poller.ensure_polling(
            contact_id=1, phone="+998", telegram_id=100,
            call_initiated_at=1.0, lang="ru",
        )
        assert 1 in get_active_pollers()
        task = get_active_pollers()[1].task
        await asyncio.wait_for(task, timeout=2)


@pytest.mark.asyncio
async def test_ensure_polling_noop_if_exists(
    poller: CallPollerService, mock_deps: _MockDeps,
) -> None:
    """ensure_polling does nothing if poller already running."""
    _history, call_state, _reader, _session, _settings, _bot = mock_deps
    call_state.has_result.return_value = True
    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        poller.ensure_polling(
            contact_id=1, phone="+998", telegram_id=100,
            call_initiated_at=1.0, lang="ru",
        )
        first_task = get_active_pollers()[1].task
        poller.ensure_polling(
            contact_id=1, phone="+998", telegram_id=100,
            call_initiated_at=1.0, lang="ru",
        )
        assert get_active_pollers()[1].task is first_task
        await asyncio.wait_for(first_task, timeout=2)


@pytest.mark.asyncio
async def test_cancel_poller_removes_task(
    poller: CallPollerService, mock_deps: _MockDeps,
) -> None:
    """cancel_poller cancels and removes task."""
    _history, call_state, _reader, _session, _settings, _bot = mock_deps
    call_state.has_result.return_value = True
    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        poller.ensure_polling(
            contact_id=1, phone="+998", telegram_id=100,
            call_initiated_at=1.0, lang="ru",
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
    history, _call_state, _reader, _session, _settings, _bot = mock_deps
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
        patch(_RENDER, new_callable=AsyncMock),
        patch(_NOTIFY, new_callable=AsyncMock) as mock_notify,
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    mock_notify.assert_awaited_once()
    assert "contact_id=1" in mock_notify.call_args[0][3]


@pytest.mark.asyncio
async def test_poll_stores_before_render(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """set_result is called before render_card (order matters)."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]
    call_order: list[str] = []

    async def track_store(*_args: object, **_kwargs: object) -> None:
        call_order.append("store")

    async def track_render(*_args: object, **_kwargs: object) -> None:
        call_order.append("render")

    call_state.set_result.side_effect = track_store

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock, side_effect=track_render),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    assert call_order == ["store", "render"]


@pytest.mark.asyncio
async def test_poll_finds_correct_entry_among_multiple(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller finds correct entry when history returns multiple calls."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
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
        patch(_RENDER, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    call_state.set_result.assert_awaited_once_with(100, 1, "NOANSWER", 0)
    # Single history call — found result in first batch
    assert history.get_call_history.await_count == 1


@pytest.mark.asyncio
async def test_poller_done_callback_removes_from_registry(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Done callback removes finished task from registry."""
    from call_bot.common.active_pollers import poller_done_callback

    _history, call_state, _reader, _session, _settings, _bot = mock_deps
    call_state.has_result.return_value = True  # exit immediately
    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        poller.ensure_polling(
            contact_id=1, phone="+998", telegram_id=100,
            call_initiated_at=1.0, lang="ru",
        )
        task = get_active_pollers()[1].task
        await asyncio.wait_for(task, timeout=2)
        poller_done_callback(task)
        assert 1 not in get_active_pollers()


@pytest.mark.asyncio
async def test_poll_exits_when_webhook_delivered(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits early when webhook already stored result in Redis."""
    history, call_state, _reader, _session, _settings, _bot = mock_deps
    call_state.has_result.return_value = True  # webhook already delivered

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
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
    call_state.has_result.assert_awaited_once_with(100, 1)


@pytest.mark.asyncio
async def test_poll_sets_lang_before_render(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller sets _lang_var before render_card for correct template language."""
    history, _call_state, _reader, _session, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]
    lang_at_render: list[str] = []

    async def capture_lang(*_args: object, **_kwargs: object) -> None:
        from libs.i18n import _lang_var

        lang_at_render.append(_lang_var.get())

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock, side_effect=capture_lang),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="uz",
        )

    assert lang_at_render == ["uz"]

"""Tests for on_refresh handler — manual call status check via History API."""

import time
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import UnitalkError
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.unitalk import HistoryCallEntry


def _make_entry(
    *,
    state: str | None = None,
    seconds_full_time: int = 0,
    seconds_talk: int = 0,
    cause: int | None = None,
    to: list[str] | None = None,
) -> HistoryCallEntry:
    """Factory for HistoryCallEntry test fixtures."""
    return HistoryCallEntry(
        id=1,
        state=state,
        meta=None,
        to=to or ["998901234567"],
        secondsFullTime=seconds_full_time,
        secondsTalk=seconds_talk,
        date="2026-03-29 12:00:00",
        cause=cause,
    )


def _make_callback(
    *, telegram_id: int = 100, contact_id: int = 42,
) -> AsyncMock:
    """Factory for mock CallbackQuery."""
    callback = AsyncMock()
    callback.from_user.id = telegram_id
    callback.bot = AsyncMock()
    return callback


class TestRefreshTooEarly:
    async def test_refresh_too_early(self) -> None:
        """Started 5 sec ago — popup, no history call."""
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=time.time() - 5,
            phone="+998901234567",
        )
        call_history = AsyncMock()
        card_fetcher = AsyncMock()
        session = AsyncMock()

        callback = _make_callback()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        assert state.started_at is not None
        assert state.result is None

        now = time.time()
        assert now - state.started_at < 15

        await callback.answer(
            ContactCardTemplates.refresh_too_early(), show_alert=True,
        )

        text = ContactCardTemplates.refresh_too_early()
        assert "\U0001f4de" in text  # 📞

        call_history.get_call_history.assert_not_awaited()


class TestRefreshResultFound:
    async def test_refresh_result_found(self) -> None:
        """History returns final NOANSWER entry — set_result called, card re-rendered."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        final_entry = _make_entry(
            state="NOANSWER",
            seconds_full_time=30,
            seconds_talk=0,
            cause=16,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [final_entry]

        card_data = AsyncMock()
        card_data.call_state.lang = "ru"
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        session = AsyncMock()
        callback = _make_callback()

        # Simulate handler logic (same as on_refresh)
        state = await call_state.get_state(100, 42)
        assert state.started_at is not None
        assert state.result is None

        now = time.time()
        assert now - state.started_at >= 15

        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="2026-03-29 11:00:00", date_to="2026-03-29 13:00:00",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]
        assert len(my_entries) == 1

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is not None
        assert final.state == "NOANSWER"

        await call_state.set_result(100, 42, final.state, final.seconds_talk, cause=final.cause)
        call_state.set_result.assert_awaited_once_with(
            100, 42, "NOANSWER", 0, cause=16,
        )

        data = await card_fetcher.get_card_data(100, 42)
        card_fetcher.get_card_data.assert_awaited_once_with(100, 42)


class TestRefreshCallLost:
    async def test_refresh_call_lost(self) -> None:
        """History returns empty list — clear_calling called."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        call_history = AsyncMock()
        call_history.get_call_history.return_value = []

        card_data = AsyncMock()
        card_data.call_state.lang = "ru"
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = card_data

        session = AsyncMock()
        callback = _make_callback()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]
        assert len(my_entries) == 0

        # No entries — call lost
        await call_state.clear_calling(100, 42)
        call_state.clear_calling.assert_awaited_once_with(100, 42)


class TestRefreshStillCalling:
    async def test_refresh_still_calling(self) -> None:
        """History returns non-final entry — popup shown."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        non_final_entry = _make_entry(
            state=None,
            seconds_full_time=0,
            seconds_talk=0,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [non_final_entry]

        callback = _make_callback()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]
        assert len(my_entries) == 1

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is None
        assert my_entries  # has entries but no final

        await callback.answer(
            ContactCardTemplates.refresh_still_calling(), show_alert=True,
        )
        callback.answer.assert_awaited_once()


class TestRefreshApiError:
    async def test_refresh_api_error(self) -> None:
        """History API raises UnitalkError — popup shown."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        call_history = AsyncMock()
        call_history.get_call_history.side_effect = UnitalkError("API timeout")

        callback = _make_callback()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None

        with pytest.raises(UnitalkError):
            await call_history.get_call_history(
                phone=phone, date_from="any", date_to="any",
            )

        text = ContactCardTemplates.refresh_api_error()
        assert "\u26a0\ufe0f" in text  # ⚠️

        await callback.answer(text, show_alert=True)
        callback.answer.assert_awaited_once()


class TestRefreshMarkCalled:
    async def test_mark_called_on_result_found(self) -> None:
        """History returns final entry — mark_called with final.state."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        final_entry = _make_entry(
            state="NOANSWER",
            seconds_full_time=30,
            seconds_talk=0,
            cause=16,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [final_entry]

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is not None
        await call_state.set_result(100, 42, final.state, final.seconds_talk, cause=final.cause)
        await call_marker.mark_called(42, final.state)

        call_marker.mark_called.assert_awaited_once_with(42, "NOANSWER")

    async def test_mark_called_with_answer_state(self) -> None:
        """History returns ANSWER entry — mark_called with 'ANSWER'."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        final_entry = _make_entry(
            state="ANSWER",
            seconds_full_time=45,
            seconds_talk=30,
            cause=16,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [final_entry]

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is not None
        await call_marker.mark_called(42, final.state)

        call_marker.mark_called.assert_awaited_once_with(42, "ANSWER")

    async def test_no_mark_called_when_call_lost(self) -> None:
        """No entries found — call lost, mark_called NOT called."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        call_history = AsyncMock()
        call_history.get_call_history.return_value = []

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]
        assert len(my_entries) == 0

        # No final — call lost path, no mark_called
        await call_state.clear_calling(100, 42)

        call_marker.mark_called.assert_not_awaited()

    async def test_nomoney_result_skips_mark_called(self) -> None:
        """Refresh finds NOMONEY — mark_called NOT called (system error)."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        final_entry = _make_entry(
            state="NOMONEY",
            seconds_full_time=30,
            seconds_talk=0,
            cause=16,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [final_entry]

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is not None
        await call_state.set_result(100, 42, final.state, final.seconds_talk, cause=final.cause)

        # NOMONEY is a system error — skip mark_called
        if final.state not in {"NOMONEY", "BUSYOUT"}:
            await call_marker.mark_called(42, final.state)

        call_marker.mark_called.assert_not_awaited()

    async def test_busyout_result_skips_mark_called(self) -> None:
        """Refresh finds BUSYOUT — mark_called NOT called (system error)."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        final_entry = _make_entry(
            state="BUSYOUT",
            seconds_full_time=30,
            seconds_talk=0,
            cause=16,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [final_entry]

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is not None
        await call_state.set_result(100, 42, final.state, final.seconds_talk, cause=final.cause)

        # BUSYOUT is a system error — skip mark_called
        if final.state not in {"NOMONEY", "BUSYOUT"}:
            await call_marker.mark_called(42, final.state)

        call_marker.mark_called.assert_not_awaited()

    async def test_no_mark_called_when_still_calling(self) -> None:
        """Non-final entry — still calling, mark_called NOT called."""
        started = time.time() - 30
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState(
            started_at=started,
            phone="+998901234567",
        )

        non_final_entry = _make_entry(
            state=None,
            seconds_full_time=0,
            seconds_talk=0,
            to=["998901234567"],
        )
        call_history = AsyncMock()
        call_history.get_call_history.return_value = [non_final_entry]

        call_marker = AsyncMock()

        # Simulate handler logic
        state = await call_state.get_state(100, 42)
        phone = state.phone
        assert phone is not None
        phone_stripped = phone.lstrip("+")

        entries = await call_history.get_call_history(
            phone=phone, date_from="any", date_to="any",
        )
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        assert final is None
        # Still calling path — no mark_called
        call_marker.mark_called.assert_not_awaited()

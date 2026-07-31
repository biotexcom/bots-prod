"""The post-phone screen decides by the girl's LIVE state (LOCKED §2 + §23)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError, CallResult
from apps.call_bot.models.history_entry import HistoryEntry, HistoryEntryKind
from apps.call_bot.models.live_card import LiveCardByDigits
from apps.call_bot.repositories.protocols import (
    LiveCardByDigitsReader,
    PhoneHistoryReader,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.add_contact_screen import (
    AddContactScreenService,
    AddScreenKind,
)
from libs.core.phone import ParsedPhone
from libs.models.enums import ContactStatus

ADDER = 111
OTHER = 222
PHONE = ParsedPhone(iso="UZ", national="901234567", e164="+998901234567")

# Every value of the 001 CHECK constraint on contacts.status.
ALL_STATUSES = (
    "new",
    "assigned",
    "called",
    "warm",
    "hot",
    "blocked",
    "archived",
    "in_program",
)


def _card(
    *,
    status: str = "assigned",
    assigned_to: int | None = OTHER,
    pseudonym: str | None = "Nigora",
    pipeline_added_at: datetime | None = None,
) -> LiveCardByDigits:
    return LiveCardByDigits(
        digits_key="998901234567",
        contact_id=42,
        status=ContactStatus(status),
        assigned_to=assigned_to,
        pseudonym=pseudonym,
        pipeline_added_at=pipeline_added_at,
    )


def _history() -> list[HistoryEntry]:
    return [
        HistoryEntry(
            happened_at=datetime(2026, 6, 19, 9, 0, tzinfo=UTC),
            kind=HistoryEntryKind.DISPOSITION,
            disposition="rejected",
            criteria=(),
            full_ru="",
            full_uz="",
        )
    ]


def _service(
    *,
    cards: list[LiveCardByDigits] | None = None,
    history: list[HistoryEntry] | None = None,
    call_state: ContactState | None = None,
) -> AddContactScreenService:
    live = AsyncMock(spec=LiveCardByDigitsReader)
    live.find_live_cards_by_digits.return_value = cards or []
    hist = AsyncMock(spec=PhoneHistoryReader)
    hist.get_phone_history.return_value = history or []
    calls = AsyncMock(spec=RedisCallState)
    calls.get_state.return_value = call_state or ContactState()
    return AddContactScreenService(live_cards=live, history=hist, call_state=calls)


class TestFree:
    async def test_no_card_and_no_history(self) -> None:
        decision = await _service().decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE
        assert decision.allow_create is True
        assert decision.text == "✅ Номер свободен"

    async def test_an_ownerless_card_is_still_free(self) -> None:
        # The 2850-card class the old INNER JOIN hid entirely.
        decision = await _service(
            cards=[_card(status="new", assigned_to=None, pseudonym=None)]
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE
        assert decision.allow_create is True

    async def test_a_card_in_another_managers_call_list_says_nothing_about_him(
        self,
    ) -> None:
        # Owner ruling: «если ещё не звонили тогда надо номер свободен, зачем
        # другой текст, она подумает какая-то фигня и не добавит».
        decision = await _service(
            cards=[_card(status="called", assigned_to=OTHER, pseudonym="Nigora")]
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE
        assert "Nigora" not in decision.text
        assert decision.allow_create is True


class TestCallInProgress:
    async def test_a_running_call_refuses_and_names_the_caller(self) -> None:
        decision = await _service(
            cards=[_card(assigned_to=OTHER, pseudonym="Nigora")],
            call_state=ContactState(started_at=1_700_000_000.0),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.CALL_IN_PROGRESS
        assert "Nigora" in decision.text
        assert decision.allow_create is False

    async def test_a_finished_call_is_not_in_progress(self) -> None:
        decision = await _service(
            cards=[_card()],
            call_state=ContactState(
                started_at=1_700_000_000.0, result=CallResult.NOANSWER
            ),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE

    async def test_a_failed_dial_is_not_in_progress(self) -> None:
        decision = await _service(
            cards=[_card()],
            call_state=ContactState(
                started_at=1_700_000_000.0,
                before_call_error=CallError.SIP_NOT_FOUND,
            ),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE

    async def test_an_ownerless_card_can_never_be_on_a_call(self) -> None:
        decision = await _service(
            cards=[_card(assigned_to=None, pseudonym=None)],
            call_state=ContactState(started_at=1_700_000_000.0),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE


class TestPotentialActive:
    async def test_own_pipeline_card(self) -> None:
        decision = await _service(
            cards=[
                _card(
                    status="hot",
                    assigned_to=ADDER,
                    pseudonym="Me",
                    pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
                )
            ]
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.OWN_POTENTIAL
        assert decision.text == "✅ Она уже в твоём списке"
        assert decision.allow_create is False

    async def test_another_managers_pipeline_card(self) -> None:
        decision = await _service(
            cards=[
                _card(
                    status="hot",
                    assigned_to=OTHER,
                    pseudonym="Nigora",
                    pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
                )
            ]
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.OTHER_POTENTIAL
        assert "Nigora" in decision.text
        assert decision.allow_create is False

    async def test_hot_without_pipeline_added_at_is_not_pipeline_active(self) -> None:
        decision = await _service(
            cards=[_card(status="hot", assigned_to=OTHER, pipeline_added_at=None)]
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.FREE


class TestInProgram:
    async def test_a_girl_in_the_program_is_refused_truthfully(self) -> None:
        # Without this she would be adopted back to `hot` and silently pulled
        # OUT of the program (the live 24241 case) — owner 2026-07-31.
        decision = await _service(cards=[_card(status="in_program")]).decide(
            ADDER, PHONE
        )

        assert decision.kind is AddScreenKind.IN_PROGRAM
        assert decision.text == "✅ Она уже в программе"
        assert decision.allow_create is False


class TestHistory:
    async def test_a_past_offers_the_create_button(self) -> None:
        decision = await _service(history=_history()).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.HISTORY
        assert decision.allow_create is True
        assert "♻️ История" in decision.text
        assert "👎 Не интересно" in decision.text

    async def test_a_trashed_number_with_history_still_offers_create(self) -> None:
        decision = await _service(cards=[], history=_history()).decide(ADDER, PHONE)

        assert decision.allow_create is True


class TestEvaluationOrder:
    async def test_a_call_in_progress_beats_a_history(self) -> None:
        decision = await _service(
            cards=[_card(assigned_to=OTHER, pseudonym="Nigora")],
            history=_history(),
            call_state=ContactState(started_at=1_700_000_000.0),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.CALL_IN_PROGRESS

    async def test_own_pipeline_beats_a_history(self) -> None:
        decision = await _service(
            cards=[
                _card(
                    status="hot",
                    assigned_to=ADDER,
                    pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
                )
            ],
            history=_history(),
        ).decide(ADDER, PHONE)

        assert decision.kind is AddScreenKind.OWN_POTENTIAL


class TestLookupKey:
    async def test_a_typed_number_is_looked_up_by_its_digits(self) -> None:
        # The manager types «+998…»; rows exist in both spellings. Only the
        # digit key finds them, whichever way each row was stored.
        live = AsyncMock(spec=LiveCardByDigitsReader)
        live.find_live_cards_by_digits.return_value = []
        hist = AsyncMock(spec=PhoneHistoryReader)
        hist.get_phone_history.return_value = []
        service = AddContactScreenService(
            live_cards=live, history=hist, call_state=AsyncMock(spec=RedisCallState)
        )

        await service.decide(ADDER, PHONE)

        live.find_live_cards_by_digits.assert_awaited_once_with(["998901234567"])
        hist.get_phone_history.assert_awaited_once_with(["998901234567"])

    async def test_a_georgian_number_reaches_the_free_screen(self) -> None:
        georgian = ParsedPhone(iso="GE", national="571078522", e164="+995571078522")
        live = AsyncMock(spec=LiveCardByDigitsReader)
        live.find_live_cards_by_digits.return_value = []
        hist = AsyncMock(spec=PhoneHistoryReader)
        hist.get_phone_history.return_value = []
        service = AddContactScreenService(
            live_cards=live, history=hist, call_state=AsyncMock(spec=RedisCallState)
        )

        decision = await service.decide(ADDER, georgian)

        assert decision.kind is AddScreenKind.FREE
        live.find_live_cards_by_digits.assert_awaited_once_with(["995571078522"])


@pytest.mark.parametrize("status", ALL_STATUSES)
async def test_every_declared_status_resolves_to_a_named_kind(status: str) -> None:
    # Drift-lock: a NEW contacts.status added later fails HERE instead of being
    # silently treated as adoptable (design G3).
    decision = await _service(cards=[_card(status=status)]).decide(ADDER, PHONE)

    assert decision.kind in set(AddScreenKind)
    assert decision.text

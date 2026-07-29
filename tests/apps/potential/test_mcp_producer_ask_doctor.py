"""f9 §4.1 — `ask_doctor`: the manager's pre-entry question to the girl's doctor.

The seatbelt ORDER is the unit under test (mock at the service boundary, deps
resolved through a fresh request sub-container, C15) — code belts run BEFORE the
doctor is ever bothered (item 4).
"""

from __future__ import annotations

import importlib
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from dishka import AnyOf, AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.mcp_producer_messages import ProducerMsg
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.passport_repo import (
    PassportRecord,
    PassportRepository,
)
from apps.potential.repositories.protocols import EventReader, EventWriter
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.protocols import CardFetcher
from libs.doctor_link import DoctorCaseNotFoundError, DoctorDispatcher, QuestionAsk
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import Surface
from libs.repositories.protocols import ManagerAuthChecker


class _Mocks:
    def __init__(self) -> None:
        self.fetcher = AsyncMock()
        self.passports = AsyncMock(spec=PassportRepository)
        self.events = AsyncMock()
        self.doctor_dispatcher = AsyncMock()
        self.doctor_dispatcher.ask_question.return_value = 909
        # F2-68 case-1: the package reader. Default = a girl with no workup,
        # so every pre-fix-5 test keeps asserting the card+passport shape.
        self.dispatch_service = AsyncMock(spec=DoctorDispatchService)
        self.dispatch_service.question_package.return_value = (None, "")
        self.managers = AsyncMock()


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher

    @provide(scope=Scope.REQUEST)
    def passports(self) -> PassportRepository:
        return self._m.passports

    @provide(scope=Scope.REQUEST)
    def events(self) -> AnyOf[EventWriter, EventReader]:
        # fix-2 C20: the reply-is-read pass reads her events back.
        return self._m.events

    @provide(scope=Scope.REQUEST)
    def doctor_dispatcher(self) -> DoctorDispatcher:
        return self._m.doctor_dispatcher

    @provide(scope=Scope.REQUEST)
    def managers(self) -> ManagerAuthChecker:
        return self._m.managers

    @provide(scope=Scope.REQUEST)
    def dispatch_service(self) -> DoctorDispatchService:
        return self._m.dispatch_service


def _passport_row(*, dob: date | None) -> PassportRecord:
    return PassportRecord(
        id=44,
        contact_id=101,
        surname="KARIMOVA",
        given_name="AZIZA",
        patronymic=None,
        dob=dob,
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-passport-1",
        created_at=None,
    )


def _question_event(eid: int = 10) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "manager",
            "text_ru": "можно ли её?",
            "question": {"kind": "pre_entry", "program": "surrogate"},
        },
        created_at=datetime(2026, 7, 20, tzinfo=UTC),
        created_by=777,
    )


def _card(*, age: int | None = 24, events: list[CandidateEvent] | None = None) -> Any:
    card = MagicMock()
    card.analyses.kind = TrackBStageKind.EMPTY
    card.contact.age = age
    card.contact.name = "Азиза"
    card.events = events or []
    return card


@pytest.fixture
def mocks() -> _Mocks:
    m = _Mocks()
    m.fetcher.fetch_card.return_value = _card()
    m.passports.latest_for_contact.return_value = _passport_row(dob=date(2000, 1, 2))
    m.events.append.return_value = 500
    m.managers.get_by_telegram_id.return_value = MagicMock(pseudonym="Дана")
    return m


@pytest.fixture
async def container(mocks: _Mocks) -> Any:
    c = make_async_container(_Deps(mocks))
    yield c
    await c.close()


@pytest.fixture
def tools(container: AsyncContainer) -> dict[str, Any]:
    clear_registry()
    import apps.potential.mcp_producer_tools as mod

    importlib.reload(mod)
    return {t.name: t for t in all_tools()}


def _ctx(
    container: AsyncContainer,
    *,
    confirmed: bool = True,
    file_id: str | None = None,
) -> ToolContext:
    return ToolContext(
        telegram_id=777,
        bot=AsyncMock(),
        surface=Surface.MANAGER_ANALYSES,
        container=container,
        contact_id=101,
        confirmed=confirmed,
        file_id=file_id,
    )


def _args(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "text_ru": "можно ли её в сурмаму при гипертонии?",
        "text_uz": "gipertoniya bilan surmama mumkinmi?",
        "program": "surrogate",
        "kind": "pre_entry",
    }
    base.update(over)
    return base


def _text_of(result: Any) -> str:
    return str(result["content"][0]["text"])


async def test_ask_doctor_is_registered_on_the_manager_surface(
    tools: dict[str, Any],
) -> None:
    assert "ask_doctor" in tools


async def test_happy_path_asks_the_doctor_and_writes_the_question_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["ask_doctor"].run(_args(), _ctx(container))

    ask = mocks.doctor_dispatcher.ask_question.await_args.args[0]
    assert isinstance(ask, QuestionAsk)
    assert ask.contact_id == 101
    assert ask.program == "surrogate"
    assert ask.sender_name == "Дана"
    assert ask.passport_file_id == "tg-passport-1"

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["direction"] == "manager"
    assert payload["question"] == {
        "kind": "pre_entry",
        "program": "surrogate",
        "repeat": None,
    }
    assert payload["topic_message_id"] == 909
    assert "909" in _text_of(result)
    assert not result.get("is_error")


async def test_a_second_ask_is_refused_while_one_is_open(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # f9 §4.1 belt 2 — ONE open question per girl; the doctor is not bothered.
    mocks.fetcher.fetch_card.return_value = _card(events=[_question_event()])

    result = await tools["ask_doctor"].run(_args(), _ctx(container))

    assert ProducerMsg.QUESTION_ALREADY_OPEN in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_repeat_entry_without_its_two_facts_is_an_error(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # §4.18-C1 re-homed: a repeat ask needs when she gave birth + whether it
    # was a cesarean.
    result = await tools["ask_doctor"].run(
        _args(kind="repeat_entry", repeat_source="history"), _ctx(container)
    )

    assert ProducerMsg.REPEAT_FACTS_REQUIRED in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()


async def test_repeat_entry_with_its_facts_rides_through(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["ask_doctor"].run(
        _args(
            kind="repeat_entry",
            repeat_source="history",
            repeat_birth="2024-03",
            repeat_cesarean=True,
        ),
        _ctx(container),
    )

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["question"]["repeat"] == {
        "source": "history",
        "birth": "2024-03",
        "cesarean": True,
    }


async def test_a_donor_ask_for_a_girl_over_31_never_reaches_the_doctor(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # f9 §4.1 belt 3 (item 4): the age gates answer instantly, in code.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(1992, 1, 2)
    )
    mocks.fetcher.fetch_card.return_value = _card(age=34)

    result = await tools["ask_doctor"].run(_args(program="donor"), _ctx(container))

    # A refusal is a NORMAL text result the brain relays (module docstring).
    assert "donor age 34 exceeds" in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_a_pre_confirm_turn_is_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["ask_doctor"].run(_args(), _ctx(container, confirmed=False))

    assert ProducerMsg.NOT_CONFIRMED in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()


async def test_a_captured_file_rides_along_code_supplied(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["ask_doctor"].run(_args(), _ctx(container, file_id="tg-file-9"))

    ask = mocks.doctor_dispatcher.ask_question.await_args.args[0]
    assert list(ask.files) == [("tg-file-9", "document")]
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["file_ids"] == ["tg-file-9"]


async def test_missing_text_is_an_error(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["ask_doctor"].run(_args(text_ru="  "), _ctx(container))

    assert result.get("is_error")
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()


def _ruled_events() -> list[CandidateEvent]:
    return [
        _question_event(),
        CandidateEvent(
            id=11,
            contact_id=101,
            event_type=EventType.PRE_ENTRY_DECISION,
            payload={
                "question_event_id": 10,
                "program": "surrogate",
                "answer": "no",
                "full_ru": "нельзя",
            },
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
            created_by=555,
        ),
    ]


async def test_cancel_writes_the_event_and_flips_the_topic(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # f9 §4.9: the event is the record, then the surface flips ❓→🚫.
    mocks.fetcher.fetch_card.return_value = _card(events=[_question_event()])

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["question_event_id"] == 10
    assert payload["full_ru"] == "передумали"
    assert (
        mocks.events.append.await_args.kwargs["event_type"]
        is EventType.DOCTOR_QUESTION_CANCELLED
    )
    mocks.doctor_dispatcher.cancel_question.assert_awaited_once()
    assert "cancelled" in _text_of(result)


def _lab_question_event(eid: int) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "manager",
            "text_ru": "какая пробирка?",
            "question": {"kind": "other", "performer": "lab"},
        },
        created_at=datetime(2026, 7, 21, tzinfo=UTC),
        created_by=777,
    )


async def test_cancel_targets_the_doctor_not_a_newer_lab_question(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """Post-work (reviewer fan-out, executed proof): the tool read the TOP-level
    fold view — the latest ask overall — so a newer open LAB question was the
    one it cancelled, through the DOCTOR dispatcher. The cancel must target the
    doctor's own question and leave the lab's untouched."""
    mocks.fetcher.fetch_card.return_value = _card(
        events=[_question_event(10), _lab_question_event(20)]
    )

    await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["question_event_id"] == 10


async def test_cancel_works_when_a_newer_lab_question_is_already_answered(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """Sibling of the targeting bug: with the lab's newer question ANSWERED the
    top-level view read ALLOWED and the tool refused «already answered» — for a
    doctor question that was still open and perfectly cancellable."""
    lab_reply = CandidateEvent(
        id=21,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={"direction": "lab", "reply_to_event_id": 20, "text_ru": "ЭДТА"},
        created_at=datetime(2026, 7, 21, tzinfo=UTC),
        created_by=0,
    )
    mocks.fetcher.fetch_card.return_value = _card(
        events=[_question_event(10), _lab_question_event(20), lab_reply]
    )

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    assert ProducerMsg.QUESTION_ALREADY_ANSWERED not in _text_of(result)
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["question_event_id"] == 10


async def test_cancel_after_the_answer_is_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The ruling is already recorded — the manager simply does not act on it.
    mocks.fetcher.fetch_card.return_value = _card(events=_ruled_events())

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    assert ProducerMsg.QUESTION_ALREADY_ANSWERED in _text_of(result)
    mocks.events.append.assert_not_awaited()
    mocks.doctor_dispatcher.cancel_question.assert_not_awaited()


async def test_cancel_without_an_open_question_is_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    assert ProducerMsg.NO_QUESTION_TO_CANCEL in _text_of(result)
    mocks.events.append.assert_not_awaited()


async def test_cancel_needs_the_reason_in_both_languages(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(events=[_question_event()])

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "  "}, _ctx(container)
    )

    assert result.get("is_error")
    mocks.events.append.assert_not_awaited()


def _pre_entry_deny(program: str) -> CandidateEvent:
    return CandidateEvent(
        id=11,
        contact_id=101,
        event_type=EventType.PRE_ENTRY_DECISION,
        payload={"question_event_id": 10, "program": program, "answer": "no"},
        created_at=datetime(2026, 7, 20, tzinfo=UTC),
        created_by=555,
    )


async def test_a_surrogate_ask_is_refused_after_a_pre_entry_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # f9 §4.7: the same code gate that refuses donor programs after a d2 reject.
    mocks.fetcher.fetch_card.return_value = _card(
        events=[_question_event(), _pre_entry_deny("surrogate")]
    )

    result = await tools["ask_doctor"].run(_args(), _ctx(container))

    assert ProducerMsg.SURROGATE_DENIED_PRE_ENTRY in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()


async def test_a_donor_ask_is_refused_after_a_pre_entry_donor_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(
        events=[_question_event(), _pre_entry_deny("donor")]
    )

    result = await tools["ask_doctor"].run(_args(program="donor"), _ctx(container))

    assert ProducerMsg.DONOR_DENIED_PRE_ENTRY in _text_of(result)
    mocks.doctor_dispatcher.ask_question.assert_not_awaited()


async def test_cancel_after_an_allow_is_refused_too(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """f9 post-work pin: the already-answered refusal covers ALLOWED, not just
    DENIED — "cancelling" an approved question would flip a live 🟢 to 🚫 while
    workup may already be proceeding on the doctor's yes."""
    allowed = _ruled_events()
    allowed[1] = CandidateEvent(
        id=11,
        contact_id=101,
        event_type=EventType.PRE_ENTRY_DECISION,
        payload={
            "question_event_id": 10,
            "program": "surrogate",
            "answer": "yes",
            "full_ru": "можно",
        },
        created_at=datetime(2026, 7, 20, tzinfo=UTC),
        created_by=555,
    )
    mocks.fetcher.fetch_card.return_value = _card(events=allowed)

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    assert ProducerMsg.QUESTION_ALREADY_ANSWERED in _text_of(result)
    mocks.events.append.assert_not_awaited()
    mocks.doctor_dispatcher.cancel_question.assert_not_awaited()


async def test_cancel_survives_a_missing_doctor_case(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """f9 §4.9: the event is the record — a stale/missing doctor topic must not
    fail the cancel after the event is already durably written."""
    mocks.fetcher.fetch_card.return_value = _card(events=[_question_event()])
    mocks.doctor_dispatcher.cancel_question.side_effect = DoctorCaseNotFoundError(
        "no case"
    )

    result = await tools["cancel_doctor_question"].run(
        {"full_ru": "передумали", "full_uz": "fikrimizdan qaytdik"}, _ctx(container)
    )

    mocks.events.append.assert_awaited_once()  # the record landed first
    assert not result.get("is_error"), _text_of(result)
    assert ProducerMsg.QUESTION_ALREADY_ANSWERED not in _text_of(result)


async def test_her_analyses_ride_along_when_she_has_them(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """F2-68 case-1 (owner 2026-07-26 «если предварительные анализы были»): the
    ask carries her collected set + the prior conclusion, read through the SAME
    service case-3 forwards with."""
    mocks.dispatch_service.question_package.return_value = (77, "🥼 Заключение: ок")

    await tools["ask_doctor"].run(_args(), _ctx(container))

    ask = mocks.doctor_dispatcher.ask_question.await_args.args[0]
    assert ask.send_id == 77
    assert ask.supplement == "🥼 Заключение: ок"


async def test_a_girl_with_no_workup_keeps_the_card_and_passport_package(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """The original f9 shape — provably unchanged for the no-analyses path."""
    await tools["ask_doctor"].run(_args(), _ctx(container))

    ask = mocks.doctor_dispatcher.ask_question.await_args.args[0]
    assert ask.send_id is None
    assert ask.supplement == ""

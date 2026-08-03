"""Producer MCP tools (1c §4.5) — 4 tools with CODE seatbelts. Mock at the
service boundary (the seatbelt ORDER is the unit under test); deps resolved by
the tools via a fresh request sub-container (C15)."""

from __future__ import annotations

import importlib
from datetime import UTC, date, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog.testing
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendMessage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.errors import PassportDobMissingError
from apps.potential.mcp_producer_messages import ProducerMsg
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.lab_partners_reader import LabPartnersReader, LabRow
from apps.potential.repositories.passport_repo import (
    PassportRecord,
    PassportRepository,
)
from apps.potential.repositories.protocols import EventReader, EventWriter
from apps.potential.services.identity_search import (
    IdentityCandidate,
    IdentitySearchService,
)
from apps.potential.services.passport_service import PassportApplyService
from apps.potential.services.protocols import CardFetcher, ProgramTypeSetter
from libs.core.timezone import TASHKENT
from libs.doctor_link import DoctorCaseNotFoundError, DoctorDispatcher
from libs.files.repo import FilesRepository
from libs.lab_link import (
    LabChannelClosedError,
    LabDispatcher,
    LabNotLoadedError,
)
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.llm.mcp.server import build_assistant_server
from libs.models.enums import SpeakerRole, Surface
from libs.repositories.protocols import ManagerAuthChecker
from libs.telegram.speech import compose_relayed_speech


class _Mocks:
    def __init__(self) -> None:
        self.fetcher = AsyncMock()
        self.passports = AsyncMock(spec=PassportRepository)
        self.apply = AsyncMock(spec=PassportApplyService)
        self.labs = AsyncMock(spec=LabPartnersReader)
        self.identity = AsyncMock(spec=IdentitySearchService)
        self.events = AsyncMock()
        self.event_reader = AsyncMock()
        self.setter = AsyncMock()
        self.dispatcher = AsyncMock()
        self.doctor_dispatcher = AsyncMock()
        self.doctor_dispatcher.deliver_manager_message.return_value = 909
        self.files = AsyncMock(spec=FilesRepository)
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
    def apply(self) -> PassportApplyService:
        return self._m.apply

    @provide(scope=Scope.REQUEST)
    def labs(self) -> LabPartnersReader:
        return self._m.labs

    @provide(scope=Scope.REQUEST)
    def identity(self) -> IdentitySearchService:
        return self._m.identity

    @provide(scope=Scope.REQUEST)
    def events(self) -> EventWriter:
        return self._m.events

    @provide(scope=Scope.REQUEST)
    def setter(self) -> ProgramTypeSetter:
        return self._m.setter

    @provide(scope=Scope.REQUEST)
    def dispatcher(self) -> LabDispatcher:
        return self._m.dispatcher

    @provide(scope=Scope.REQUEST)
    def doctor_dispatcher(self) -> DoctorDispatcher:
        return self._m.doctor_dispatcher

    @provide(scope=Scope.REQUEST)
    def files(self) -> FilesRepository:
        return self._m.files

    @provide(scope=Scope.REQUEST)
    def event_reader(self) -> EventReader:
        return self._m.event_reader

    @provide(scope=Scope.REQUEST)
    def managers(self) -> ManagerAuthChecker:
        return self._m.managers


def _passport_row(
    *, dob: date | None, created_at: datetime | None = None
) -> PassportRecord:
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
        created_at=created_at,
    )


def _accept_event(send_id: int = 9, eid: int = 500) -> CandidateEvent:
    """The boundary milestone the primaries fold reads."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.ANALYSIS_ACCEPTED,
        payload={"send_id": send_id, "panel_item": "hiv", "accepted_on": "2026-08-01"},
        created_at=datetime(2026, 8, 1, tzinfo=UTC),
        created_by=0,
    )


def _added_to_pipeline(eid: int = 501) -> CandidateEvent:
    """A new cycle — `compute_primaries` resets on it (grill G3)."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime(2026, 8, 2, tzinfo=UTC),
        created_by=0,
    )


def _card(*, kind: TrackBStageKind, age: int | None = 24) -> MagicMock:
    card = MagicMock()
    card.analyses.kind = kind
    # primary-and-transition §4.3: arrival no longer closes the switch — the
    # boundary is her first ACCEPTED analysis, which lives in `card.events`.
    # `came_on` stays None by default because a bare MagicMock attribute is
    # truthy and other belts read it.
    card.analyses.came_on = None
    card.contact.age = age
    card.contact.date_of_birth = None
    card.contact.program_type = None
    card.events = []  # no donor-rejection in history by default
    card.phones = []  # MagicMock is not iterable — search_identity threads this
    # ф4: no doctor verdict pending by default (a bare MagicMock flag is truthy —
    # it would falsely trip the close seatbelt). Tests that need it set it True.
    card.doctor_1st.awaiting_conclusion = False
    card.doctor_2nd.awaiting_conclusion = False
    return card


@pytest.fixture
def mocks() -> _Mocks:
    m = _Mocks()
    m.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY)
    m.passports.get.return_value = _passport_row(dob=date(2000, 1, 2))
    m.passports.latest_for_contact.return_value = _passport_row(dob=date(2000, 1, 2))
    m.labs.active_labs.return_value = [LabRow(id=1, name="Zilola", address="Ташкент")]
    m.dispatcher.create_send.return_value = 9
    m.events.append.return_value = 500
    m.apply.apply.return_value = (44, True)
    m.setter.set_program_type.return_value = True
    m.files.by_telegram_file_id.return_value = MagicMock(id=33)
    m.identity.search.return_value = []
    m.managers.get_by_telegram_id.return_value = MagicMock(pseudonym="Дана")
    m.event_reader.get_for_contact.return_value = []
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


class _Staging:
    """A list-backed `StagingStore` — fix-3 §4.6's compose-turn parking spot."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    async def append(self, tool: str, args: dict[str, Any]) -> None:
        self.items.append({"tool": tool, "args": args})

    def staged_args(self, tool: str) -> dict[str, Any] | None:
        for item in reversed(self.items):
            if item["tool"] == tool:
                return dict(item["args"])
        return None


def _ctx(
    container: AsyncContainer,
    *,
    file_id: str | None = None,
    confirmed: bool = True,
    contact_id: int | None = 101,
    staging: _Staging | None = None,
) -> ToolContext:
    # confirmed=True default: these tests exercise the ✅-turn behaviour; the
    # pre-✅ refusal has its own parametrized test below (№16a).
    # contact_id=101 default: the girl's id is CODE-supplied (finding #1) —
    # tools read ctx.contact_id, never args["contact_id"].
    return ToolContext(
        telegram_id=777,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
        file_id=file_id,
        confirmed=confirmed,
        contact_id=contact_id,
        staging=staging,
    )


def _send_args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "lab_id": 1,
        "program": "surrogate",
        "appointment_date": "2026-07-10",
        "full_ru": "сдаёт завтра",
        "full_uz": "ertaga topshiradi",
    }
    args.update(over)
    return args


def _sent_call(mocks: _Mocks) -> dict[str, Any]:
    # fix-3 Task 14: send_to_lab now also appends a PROGRAM_SWITCHED event on an
    # implicit switch, so `await_args` may be that event — pick the SENT_TO_LAB.
    for c in mocks.events.append.await_args_list:
        if c.kwargs["event_type"] == EventType.SENT_TO_LAB:
            return cast("dict[str, Any]", c.kwargs)
    raise AssertionError("no SENT_TO_LAB append")


async def test_send_to_lab_refuses_on_active_fold(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.ACTIVE)
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    assert "is_error" not in out
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_donor_age_over_limit_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(1990, 1, 1)
    )
    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_donor_age_unverifiable_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(dob=None)
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY, age=None)
    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    assert "unverifiable" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_unknown_lab_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(_send_args(lab_id=99), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_happy_path(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    ctx = _ctx(container)
    ctx.signals.dialog_id = 123  # ф2: the two-way link stamped by the engine
    out = await tools["send_to_lab"].run(_send_args(), ctx)
    assert out["content"][0]["text"] == "sent: send_id=9"
    kwargs = mocks.dispatcher.create_send.await_args.kwargs
    assert kwargs["passport_file_id"] == "tg-passport-1"
    assert kwargs["passport_name"] == "KARIMOVA AZIZA"
    assert kwargs["appointment_date"] == date(2026, 7, 10)
    ev = _sent_call(mocks)
    assert ev["event_type"] == EventType.SENT_TO_LAB
    assert ev["created_by"] == 777
    assert ev["payload"] == {
        "dialog_id": 123,  # ф2 two-way link
        "send_id": 9,
        "lab_id": 1,
        "program": "surrogate",
        "appointment_date": "2026-07-10",
        "is_retake": False,
        "passport_id": 44,
        "full_ru": "сдаёт завтра",
        "full_uz": "ertaga topshiradi",
    }


async def test_send_to_lab_retake_from_closed_fold(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert _sent_call(mocks)["payload"]["is_retake"] is True


def _link_args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "surname": "Каримова",
        "given_name": "Азиза",
        "passport_no": "AB1234567",
        "doc_type": "international",
        "dob": "2000-01-02",
    }
    args.update(over)
    return args


async def test_link_by_passport_saves_the_expiry_date(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["link_by_passport"].run(
        _link_args(expiry_date="2029-01-15"), _ctx(container, file_id="tg-passport-1")
    )
    assert mocks.apply.apply.await_args.kwargs["expiry_date"] == date(2029, 1, 15)


async def test_link_by_passport_never_refuses_an_unreadable_expiry(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # owner 2026-07-31: passport dates NEVER block. An unparseable expiry saves
    # NULL and warns the developers — a refusal here would burn a whole turn.
    with structlog.testing.capture_logs() as logs:
        out = await tools["link_by_passport"].run(
            _link_args(expiry_date="15.01.29"),
            _ctx(container, file_id="tg-passport-1"),
        )
    assert not out.get("is_error")
    assert mocks.apply.apply.await_args.kwargs["expiry_date"] is None
    assert any(log["event"] == "producer_link_expiry_unparsed" for log in logs)


async def test_link_by_passport_requires_ctx_file_id(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id=None)
    )
    assert "resend the photo" in out["content"][0]["text"]
    mocks.apply.apply.assert_not_awaited()


async def test_link_by_passport_happy_no_link_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id="tg-passport-1")
    )
    assert "passport_id=44" in out["content"][0]["text"]
    kwargs = mocks.apply.apply.await_args.kwargs
    assert kwargs["telegram_file_id"] == "tg-passport-1"
    assert kwargs["file_row_id"] == 33
    assert kwargs["dob"] == date(2000, 1, 2)
    mocks.events.append.assert_not_awaited()  # no linked_contact_id


async def test_link_by_passport_writes_link_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    ctx = _ctx(container, file_id="tg-passport-1")
    ctx.signals.dialog_id = 456  # ф2: two-way link stamped by the engine
    await tools["link_by_passport"].run(
        _link_args(
            linked_contact_id=55,
            confirmed_same_name=True,
            matched_on=["passport_no", "dob"],
            confidence="exact",
        ),
        ctx,
    )
    ev = mocks.events.append.await_args.kwargs
    assert ev["event_type"] == EventType.CONTACT_LINK_SUSPECTED
    assert ev["payload"] == {
        "dialog_id": 456,  # ф2 two-way link
        "other_contact_id": 55,
        "matched_on": ["passport_no", "dob"],
        "confidence": "exact",
        "confirmed": True,
        "passport_id": 44,
    }


async def test_link_by_passport_mrz_mismatch_hint(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.apply.apply.return_value = (44, False)
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id="tg-passport-1")
    )
    assert "mrz_ok=false" in out["content"][0]["text"]
    assert "MRZ" in out["content"][0]["text"]


async def test_set_switch_program_blocks_donor_over_age(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(1990, 1, 1)
    )
    out = await tools["set_switch_program"].run({"program": "donor"}, _ctx(container))
    assert "refused" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_set_switch_program_sets(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run(
        {"program": "surrogate"}, _ctx(container)
    )
    assert out["content"][0]["text"] == "program set: surrogate"
    mocks.setter.set_program_type.assert_awaited_once_with(
        contact_id=101, telegram_id=777, program_type="surrogate"
    )


async def test_switch_writes_program_switched_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    await tools["set_switch_program"].run(
        {"program": "surrogate_donor", "full_ru": "решила", "full_uz": "qaror"},
        _ctx(container),
    )
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.PROGRAM_SWITCHED
    assert kwargs["payload"] == {
        "dialog_id": None,  # ф2 two-way link (no capture in this unit ctx)
        "program": "surrogate_donor",
        "prev_program": "surrogate",
        "decided_by": "manager",
        "full_ru": "решила",
        "full_uz": "qaror",
    }


async def test_switch_change_requires_reason(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["set_switch_program"].run(
        {"program": "surrogate_donor"}, _ctx(container)
    )
    assert out.get("is_error") is True
    mocks.setter.set_program_type.assert_not_awaited()


async def test_first_set_needs_no_reason_and_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["set_switch_program"].run({"program": "surrogate"}, _ctx(container))
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["prev_program"] is None


async def test_noop_switch_writes_no_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.setter.set_program_type.return_value = False  # column already matched
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    await tools["set_switch_program"].run({"program": "surrogate"}, _ctx(container))
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_implicit_switch_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = None
    mocks.fetcher.fetch_card.return_value = card
    await tools["send_to_lab"].run(_send_args(), _ctx(container))
    switched = [
        c
        for c in mocks.events.append.await_args_list
        if c.kwargs["event_type"] == EventType.PROGRAM_SWITCHED
    ]
    assert len(switched) == 1
    assert switched[0].kwargs["payload"]["decided_by"] == "manager"


async def test_send_to_lab_refuses_a_program_switch_past_the_boundary(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # primary-and-transition §4.3: without this lock the Review-[10]
    # auto-persist below is a program-switch backdoor past the wall — dispatch
    # under a different program and the column silently follows.
    card = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    card.contact.program_type = "surrogate"
    card.events = [_accept_event(send_id=5)]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))

    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.setter.set_program_type.assert_not_awaited()


async def test_send_to_lab_accepts_the_matching_program_past_the_boundary(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The lock is about CHANGING the program, not about sending: a top-up under
    # her CURRENT program is exactly the legal post-boundary dispatch.
    card = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    card.contact.program_type = "surrogate"
    card.events = [_accept_event(send_id=5)]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(
        _send_args(program="surrogate"), _ctx(container)
    )

    assert "sent: send_id=9" in out["content"][0]["text"]


async def test_before_the_boundary_a_differing_program_still_dispatches(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Pre-boundary behaviour is byte-identical to today: the dispatch happens
    # AND the implicit PROGRAM_SWITCHED event is still written (Review [10]).
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))

    assert "sent: send_id=9" in out["content"][0]["text"]
    switched = [
        c
        for c in mocks.events.append.await_args_list
        if c.kwargs["event_type"] == EventType.PROGRAM_SWITCHED
    ]
    assert len(switched) == 1


async def test_switch_refused_after_the_first_accepted_analysis(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # primary-and-transition §4.3: from her first ACCEPTED analysis the program
    # decision belongs to her doctor — the manager relays, never switches.
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.contact.program_type = "donor"
    card.events = [_accept_event(send_id=9)]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "full_ru": "передумала", "full_uz": "fikri o'zgardi"},
        _ctx(container),
    )

    text = out["content"][0]["text"]
    assert "refused" in text
    assert "belongs to her doctor" in text
    mocks.setter.set_program_type.assert_not_awaited()


async def test_switch_after_primaries_stages_nothing_on_a_compose_turn(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The gate sits ABOVE the stage point — a refused switch never parks.
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.contact.program_type = "donor"
    card.events = [_accept_event(send_id=9)]
    mocks.fetcher.fetch_card.return_value = card
    staging = _Staging()

    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "full_ru": "передумала", "full_uz": "fikri o'zgardi"},
        _ctx(container, confirmed=False, staging=staging),
    )

    assert "refused" in out["content"][0]["text"]
    assert staging.items == []


async def test_switch_after_arrival_but_before_any_accept_still_goes_through(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The owner's «пришла, но сдача сорвалась» escape: arrival alone no longer
    # closes the switch — this REVERSES the fix-3 §4.14 came-gate.
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.contact.program_type = "donor"
    card.analyses.came_on = date(2026, 7, 30)
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "full_ru": "передумала", "full_uz": "fikri o'zgardi"},
        _ctx(container),
    )

    assert out["content"][0]["text"] == "program set: surrogate"
    mocks.setter.set_program_type.assert_awaited_once()


async def test_the_wall_ignores_a_doctor_decided_by_argument(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # §4.3 / D3: the wall never reads `decided_by` — a doctor-decided switch
    # rides his OWN surface (`program_switched_by_doctor`), so the brain cannot
    # talk its way past the gate by labelling the call.
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.contact.program_type = "donor"
    card.events = [_accept_event(send_id=9)]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["set_switch_program"].run(
        {
            "program": "surrogate",
            "decided_by": "doctor",
            "full_ru": "врач разрешил",
            "full_uz": "shifokor ruxsat berdi",
        },
        _ctx(container),
    )

    assert "refused" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_a_new_cycle_reopens_the_switch(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Grill G3 end-to-end: primaries are cycle-scoped, so a girl re-entering
    # потенциальные gets her program authority back.
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.contact.program_type = "donor"
    card.events = [_accept_event(send_id=9), _added_to_pipeline()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "full_ru": "передумала", "full_uz": "fikri o'zgardi"},
        _ctx(container),
    )

    assert out["content"][0]["text"] == "program set: surrogate"
    mocks.setter.set_program_type.assert_awaited_once()


async def test_switch_invalid_decided_by_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "decided_by": "alien"}, _ctx(container)
    )
    assert out.get("is_error") is True


async def test_search_identity_returns_candidates(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.identity.search.return_value = [
        IdentityCandidate(
            contact_id=55,
            name="Анна",
            dob=date(2000, 1, 2),
            in_trash=False,
            matched_on=("passport_no",),
        )
    ]
    out = await tools["search_identity"].run(
        {"passport_no": "AB1234567", "dob": "2000-01-02"},
        _ctx(container),
    )
    text = out["content"][0]["text"]
    assert "55" in text and "passport_no" in text
    kwargs = mocks.identity.search.await_args.kwargs
    assert kwargs["exclude_contact_id"] == 101


async def test_garbage_args_return_error_result_not_crash(
    tools: dict[str, Any], container: AsyncContainer
) -> None:
    out = await tools["send_to_lab"].run(
        _send_args(lab_id="not-an-int"), _ctx(container)
    )
    assert out.get("is_error") or "error" in out["content"][0]["text"].lower()


async def test_tools_visible_only_to_manager_analyses(
    tools: dict[str, Any], container: AsyncContainer
) -> None:
    manager_ctx = ToolContext(
        telegram_id=1,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
    )
    treatment_ctx = ToolContext(
        telegram_id=1,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.TREATMENT,
    )
    _, manager_names = build_assistant_server(manager_ctx)
    _, treatment_names = build_assistant_server(treatment_ctx)
    for name in (
        "send_to_lab",
        "link_by_passport",
        "set_switch_program",
        "search_identity",
    ):
        assert f"mcp__assistant__{name}" in manager_names
        assert f"mcp__assistant__{name}" not in treatment_names


# --- review-fix pins (code-review 2026-07-04, findings 1/2/5/6/8/10) ---


async def test_send_to_lab_resolves_latest_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "sent" in out["content"][0]["text"]
    mocks.passports.latest_for_contact.assert_awaited_once_with(101)
    payload = _sent_call(mocks)["payload"]
    assert payload["passport_id"] == 44  # the RESOLVED row id


async def test_send_to_lab_refuses_without_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "no passport on file" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_a_new_girl_stages_a_send_behind_a_staged_link(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # THE fix-3 blocker, reproduced live 2026-07-31: the passport is being read
    # on THIS very turn, so `contact_passports` is still empty at compose time.
    mocks.passports.latest_for_contact.return_value = None
    staging = _Staging()
    ctx = _ctx(container, confirmed=False, staging=staging, file_id="tg-passport-1")
    await tools["link_by_passport"].run(_link_args(dob="2000-01-02"), ctx)
    out = await tools["send_to_lab"].run(_send_args(), ctx)
    assert out["content"][0]["text"].startswith("staged: send_to_lab")
    assert [i["tool"] for i in staging.items] == ["link_by_passport", "send_to_lab"]


async def test_the_staged_dob_still_gates_the_donor_program(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # grill G6: the gate must read the STAGED dob through the SAME parser the
    # link tool uses, or an over-age girl slips through to the press.
    mocks.passports.latest_for_contact.return_value = None
    staging = _Staging()
    ctx = _ctx(container, confirmed=False, staging=staging, file_id="tg-passport-1")
    await tools["link_by_passport"].run(_link_args(dob="1980-01-02"), ctx)
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(program="donor"), ctx)
    text = out["content"][0]["text"]
    assert text.startswith("refused:")
    # The refusal must come from the AGE gate reading the staged dob — not
    # from the no-passport branch, which would pass this test by accident.
    assert "46" in text
    assert [i["tool"] for i in staging.items] == ["link_by_passport"]


async def test_no_passport_and_no_staged_link_still_refuses_with_the_way_out(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=False, staging=_Staging())
    )
    text = out["content"][0]["text"]
    assert text.startswith("refused:")
    assert "link_by_passport" in text  # a wrong-ordered brain self-corrects


async def test_the_press_path_is_unchanged_without_a_row(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # At the press there IS no staging (link ran first at precedence 0). A
    # missing row there means the link crashed — refuse exactly as before.
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"].startswith("refused:")
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_a_stale_passport_no_longer_refuses_the_send(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # owner 2026-07-31: passport dates never block — the manager decides.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"] == "sent: send_id=9"
    mocks.dispatcher.create_send.assert_awaited_once()


async def test_a_stale_passport_rides_the_staged_reply_as_one_note(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The note is CODE-guaranteed on the COMPOSE turn (grill G4) and names only
    # facts the manager can see: a read date, an offer (case-bank C37).
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    staging = _Staging()
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(
            _send_args(), _ctx(container, confirmed=False, staging=staging)
        )
    text = out["content"][0]["text"]
    assert text.startswith("staged: send_to_lab")
    assert "2026-01-05" in text
    assert "fresh photo" in text
    assert len(staging.items) == 1


async def test_the_press_path_adds_no_stale_note(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Post-commit noise: the send already happened, the note would teach nothing.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 1, 5, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "fresh photo" not in out["content"][0]["text"]


async def test_a_fresh_passport_stages_without_any_note(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The note must be earned: a passport read yesterday says nothing extra.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(
            _send_args(), _ctx(container, confirmed=False, staging=_Staging())
        )
    assert out["content"][0]["text"] == "staged: send_to_lab — will commit on ✅"


def test_send_schema_has_no_passport_id(tools: dict[str, Any]) -> None:
    schema = tools["send_to_lab"].input_schema
    assert "passport_id" not in schema["properties"]
    assert "passport_id" not in schema["required"]


async def test_send_to_lab_donor_rejected_gate(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [2] the deterministic B10 gate survives the button flow's deletion.
    with patch(
        "apps.potential.mcp_producer_tools.is_donor_rejected",
        return_value=True,
    ):
        out = await tools["send_to_lab"].run(
            _send_args(program="donor"), _ctx(container)
        )
    assert "refused" in out["content"][0]["text"]
    assert "2nd doctor" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_set_switch_program_donor_rejected_gate(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    with patch(
        "apps.potential.mcp_producer_tools.is_donor_rejected",
        return_value=True,
    ):
        out = await tools["set_switch_program"].run(
            {"program": "donor"}, _ctx(container)
        )
    assert "refused" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_send_to_lab_lab_not_loaded_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [6] live-table seatbelt vs boot snapshot: the DISTINCT LabNotLoadedError
    # (raised before any insert) → clean refusal.
    mocks.dispatcher.create_send.side_effect = LabNotLoadedError(1)
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    assert "restart" in out["content"][0]["text"]
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_deep_keyerror_propagates(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # A KeyError from the POST-COMMIT snapshot/board path must NOT be
    # misdiagnosed as "lab not loaded" — it propagates to the mcp_tool_crashed
    # choke point with its traceback (silent-failure review [1]).
    mocks.dispatcher.create_send.side_effect = KeyError("panel")
    with pytest.raises(KeyError):
        await tools["send_to_lab"].run(_send_args(), _ctx(container))
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_event_write_failure_still_reports_sent(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [5] the send row is committed — a crash here would cause a retry
    # duplicate; return success + page the topic instead.
    mocks.events.append.side_effect = RuntimeError("db blip")
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    text = out["content"][0]["text"]
    assert text.startswith("sent: send_id=9")
    assert "event write failed" in text


async def test_send_to_lab_program_switched_write_failure_still_sends(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # review [5], second guard: SENT_TO_LAB is committed and the program column
    # is switched; a failing PROGRAM_SWITCHED *history* write must NOT surface as
    # failure (that would invite a duplicating retry) — it is swallowed + logged.
    # The first append (SENT_TO_LAB) succeeds, only the switch event blows up.
    async def _fail_switch(*, event_type: EventType, **_: Any) -> int:
        if event_type == EventType.PROGRAM_SWITCHED:
            raise RuntimeError("history blip")
        return 500

    mocks.events.append.side_effect = _fail_switch
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    text = out["content"][0]["text"]
    assert text == "sent: send_id=9"
    assert "event write failed" not in text
    mocks.dispatcher.create_send.assert_awaited_once()


async def test_send_to_lab_passport_exactly_60_days_is_fresh(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-3 §4.4: staleness refuses only when STRICTLY older than 60 days. A
    # passport read exactly 60 days ago (frozen today 2026-07-09 → read 2026-05-10)
    # is still fresh → dispatch proceeds. Guards the `> PASSPORT_FRESH_DAYS`
    # boundary from the positive side (a `>` → `>=` mutation flips this to refused).
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(2000, 1, 2),
        created_at=datetime(2026, 5, 10, 12, 0, tzinfo=TASHKENT),
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"] == "sent: send_id=9"
    mocks.dispatcher.create_send.assert_awaited_once()


async def test_send_to_lab_persists_dispatched_program(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [10] the dispatched program is authoritative even if the brain skipped
    # set_switch_program (contact.program_type is None in the fixture card).
    await tools["send_to_lab"].run(_send_args(), _ctx(container))
    mocks.setter.set_program_type.assert_awaited_once_with(
        contact_id=101, telegram_id=777, program_type="surrogate"
    )


async def test_link_by_passport_garbage_linked_id_pre_validated(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [8] validated BEFORE the passport transaction — no post-commit crash.
    out = await tools["link_by_passport"].run(
        _link_args(linked_contact_id="not-an-int"),
        _ctx(container, file_id="tg-passport-1"),
    )
    assert out.get("is_error")
    mocks.apply.apply.assert_not_awaited()


# ---- donor-age boundary (Post-work /test-quality mutation analysis) ----------
# DONOR_AGE_MAX_INCLUSIVE is INCLUSIVE: exactly 31 passes, 32 refuses. The
# clock is frozen (timezone.md/testing.md #16) — a real clock would rot the
# boundary as the fixture DOBs age.


@pytest.mark.parametrize(
    ("dob", "allowed"),
    [
        (date(1995, 7, 4), True),  # turns 31 today — AT the limit, allowed
        (date(1994, 7, 5), True),  # 31 (birthday tomorrow), allowed
        (date(1994, 7, 4), False),  # 32 today — over, refused
    ],
)
async def test_send_to_lab_donor_age_boundary_by_dob(
    tools: dict[str, Any],
    container: AsyncContainer,
    mocks: _Mocks,
    dob: date,
    allowed: bool,
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(dob=dob)
    with patch(
        "apps.potential.mcp_producer_tools.business_today",
        return_value=date(2026, 7, 4),
    ):
        out = await tools["send_to_lab"].run(
            _send_args(program="donor"), _ctx(container)
        )
    if allowed:
        assert "sent" in out["content"][0]["text"]
        mocks.dispatcher.create_send.assert_awaited_once()
    else:
        assert "refused" in out["content"][0]["text"]
        mocks.dispatcher.create_send.assert_not_awaited()


@pytest.mark.parametrize(("age", "allowed"), [(31, True), (32, False)])
async def test_set_switch_program_donor_anketa_age_boundary(
    tools: dict[str, Any],
    container: AsyncContainer,
    mocks: _Mocks,
    age: int,
    allowed: bool,
) -> None:
    # No passport DOB → the stored anketa age is the authority.
    mocks.passports.latest_for_contact.return_value = _passport_row(dob=None)
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY, age=age)
    out = await tools["set_switch_program"].run({"program": "donor"}, _ctx(container))
    text = out["content"][0]["text"]
    if allowed:
        assert "program set" in text
        mocks.setter.set_program_type.assert_awaited_once()
    else:
        assert "refused" in text
        mocks.setter.set_program_type.assert_not_awaited()


# ---- model-facing argument contracts (Post-work review) ----------------------
# The MCP input_schema enum is ADVISORY (the SDK never enforces it) — every
# closed-set / date arg must be gated in code and refuse, not crash.


async def test_send_to_lab_unknown_program_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(
        _send_args(program="surrogat"), _ctx(container)
    )
    assert out.get("is_error")
    assert "unknown program" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_set_switch_program_unknown_program_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run({"program": "донор"}, _ctx(container))
    assert out.get("is_error")
    mocks.setter.set_program_type.assert_not_awaited()


async def test_send_to_lab_bad_appointment_date_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(
        _send_args(appointment_date="завтра"), _ctx(container)
    )
    assert out.get("is_error")
    assert "appointment_date" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_link_by_passport_bad_dob_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # A PRESENT-but-garbage dob must refuse (the brain re-asks) — silently
    # saving dob=NULL would weaken the donor gate + the identity DOB arm.
    out = await tools["link_by_passport"].run(
        _link_args(dob="12.05.1990"), _ctx(container, file_id="tg-passport-1")
    )
    assert out.get("is_error")
    assert "dob" in out["content"][0]["text"]
    mocks.apply.apply.assert_not_awaited()


async def test_link_refuses_when_service_raises_dob_missing(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.apply.apply.side_effect = PassportDobMissingError("dob missing")
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id="tg-passport-1")
    )
    text = out["content"][0]["text"]
    assert text == ProducerMsg.PASSPORT_DOB_UNREADABLE
    assert "is_error" not in out  # a refusal is a NORMAL relayed result


async def test_search_identity_bad_dob_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["search_identity"].run(
        {"passport_no": "AB1234567", "dob": "не знаю"},
        _ctx(container),
    )
    assert out.get("is_error")
    mocks.identity.search.assert_not_awaited()


async def test_search_identity_passes_card_phones(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.phones = [MagicMock(phone="+998901112233"), MagicMock(phone="+998900000000")]
    mocks.fetcher.fetch_card.return_value = card
    await tools["search_identity"].run({"passport_no": "AB1"}, _ctx(container))
    kwargs = mocks.identity.search.await_args.kwargs
    assert kwargs["phones"] == ["+998901112233", "+998900000000"]
    assert "phone" not in kwargs


def test_search_schema_has_no_phone(tools: dict[str, Any]) -> None:
    schema = tools["search_identity"].input_schema
    assert "phone" not in schema["properties"]


def test_program_set_is_single_sourced() -> None:
    # Drift-lock: the port Literal, both app enums and the tool whitelist all
    # spell the SAME closed set — a 4th program is ONE edit in libs/lab_link.
    from typing import get_args

    from apps.lab.models.enums import LabProgram
    from apps.potential.mcp_producer_tools import _PROGRAMS
    from apps.potential.models.enums import ProgramType
    from libs.lab_link import LabLinkProgram

    literal = set(get_args(LabLinkProgram.__value__))
    assert set(_PROGRAMS) == literal
    assert {p.value for p in ProgramType} == literal
    assert {p.value for p in LabProgram} == literal


# ---- №16a (1d Task 2): write tools refuse BEFORE the ✅ turn -----------------


async def test_send_to_lab_refuses_unconfirmed(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container, confirmed=False))
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_link_by_passport_refuses_unconfirmed(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id="tg-passport-1", confirmed=False)
    )
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
    mocks.apply.apply.assert_not_awaited()


async def test_set_switch_program_refuses_unconfirmed(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run(
        {"program": "surrogate"},
        _ctx(container, confirmed=False),
    )
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_search_identity_is_not_confirm_gated(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Read-only tools run mid-dialog by design — the ladder search happens
    # BEFORE any confirm screen exists.
    out = await tools["search_identity"].run(
        {"passport_no": "AB1234567"},
        _ctx(container, confirmed=False),
    )
    assert "is_error" not in out
    mocks.identity.search.assert_awaited_once()


# ---- 1d Task 11: reschedule_send + close_send --------------------------------

_SENT_PAYLOAD = {
    "send_id": 9,
    "lab_id": 1,
    "program": "surrogate",
    "appointment_date": "2026-07-10",
    "passport_id": 44,
}


def _active_card(*, send_id: int | None = 9) -> MagicMock:
    from datetime import UTC, datetime

    from apps.potential.models.analyses_state import AnalysesState
    from apps.potential.models.candidate_event import CandidateEvent

    card = _card(kind=TrackBStageKind.ACTIVE)
    card.analyses = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=date(2026, 7, 10),
        send_id=send_id,
        is_retake=True,
    )
    card.events = [
        CandidateEvent(
            id=1,
            contact_id=101,
            event_type=EventType.SENT_TO_LAB,
            payload=dict(_SENT_PAYLOAD),
            created_at=datetime(2026, 7, 5, tzinfo=UTC),
            created_by=77,
        )
    ]
    return card


async def test_reschedule_cancels_and_recreates(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.create_send.return_value = 12
    out = await tools["reschedule_send"].run(
        {
            "new_date": "2026-07-15",
            "full_ru": "перенесла на 15-е",
            "full_uz": "15-ga ko'chirdi",
        },
        _ctx(container),
    )
    assert "is_error" not in out, out
    mocks.dispatcher.cancel_send.assert_awaited_once_with(9, reason="rescheduled")
    create_kwargs = mocks.dispatcher.create_send.await_args.kwargs
    assert create_kwargs["lab_id"] == 1
    assert create_kwargs["program"] == "surrogate"
    assert create_kwargs["appointment_date"] == date(2026, 7, 15)
    assert create_kwargs["passport_file_id"] == "tg-passport-1"
    event_payload = mocks.events.append.await_args.kwargs["payload"]
    assert event_payload["supersedes_send_id"] == 9
    assert event_payload["send_id"] == 12
    assert event_payload["is_retake"] is True  # carried, not recomputed


async def test_reschedule_carries_the_brains_importance_flag(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-6 T5 (F2-33): the brain judges whether the card SHOWS the reason; the
    # record keeps the words either way.
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.create_send.return_value = 12
    out = await tools["reschedule_send"].run(
        {
            "new_date": "2026-07-15",
            "full_ru": "перенесла на 15-е",
            "full_uz": "15-ga ko'chirdi",
            "important": False,
        },
        _ctx(container),
    )
    assert "is_error" not in out, out
    assert mocks.events.append.await_args.kwargs["payload"]["important"] is False


async def test_reschedule_without_the_flag_leaves_the_key_absent(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # No flag → no key: `reason_is_important` keeps its legacy fallback for the
    # events written before the brain had a say.
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.create_send.return_value = 12
    await tools["reschedule_send"].run(
        {
            "new_date": "2026-07-15",
            "full_ru": "перенесла на 15-е",
            "full_uz": "15-ga ko'chirdi",
        },
        _ctx(container),
    )
    assert "important" not in mocks.events.append.await_args.kwargs["payload"]


async def test_reschedule_refuses_a_reasonless_call(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-6 T5 Step 4b — the F2-36 belt (owner 2026-07-28 «добавь»): every
    # reschedule carries the manager's reason. The refusal IS the one free
    # in-turn retry, and it fires BEFORE any side effect.
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["reschedule_send"].run(
        {"new_date": "2026-07-15", "full_ru": "  ", "full_uz": ""},
        _ctx(container),
    )
    assert "reason_required" in out["content"][0]["text"]
    mocks.dispatcher.cancel_send.assert_not_awaited()
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_reschedule_refuses_a_one_language_reason(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-6 Post-work (test-coverage review): `all(...)` over BOTH languages —
    # an `any` regression passed every existing test because the only refusal
    # fixture had both fields blank. The reason is a PAIR or it is missing.
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["reschedule_send"].run(
        {"new_date": "2026-07-15", "full_ru": "перенос", "full_uz": ""},
        _ctx(container),
    )
    assert "reason_required" in out["content"][0]["text"]
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_reschedule_refuses_when_not_active(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY)
    out = await tools["reschedule_send"].run(
        {"new_date": "2026-07-15"}, _ctx(container)
    )
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_reschedule_refuses_pre1c_active(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # C16: a manual-flow-era ACTIVE stage has no lab send to move.
    mocks.fetcher.fetch_card.return_value = _active_card(send_id=None)
    out = await tools["reschedule_send"].run(
        {"new_date": "2026-07-15"}, _ctx(container)
    )
    assert "refused" in out["content"][0]["text"]
    assert "without a lab dispatch" in out["content"][0]["text"]


async def test_reschedule_bad_date_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["reschedule_send"].run({"new_date": "в четверг"}, _ctx(container))
    assert out.get("is_error") is True
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_reschedule_requires_confirmed(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-3 §4.6: the ladder now runs BEFORE the ✅ gate, so the card must pass
    # it for the gate to be what refuses (an EMPTY fold would refuse earlier,
    # for a different and no longer interesting reason).
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["reschedule_send"].run(
        {"new_date": "2026-07-15", "full_ru": "перенесла", "full_uz": "ko'chirdi"},
        _ctx(container, confirmed=False),
    )
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_close_active_cancels_send_and_writes_reasoned_close(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["close_send"].run(
        {
            "close_date": "2026-07-12",
            "full_ru": "Не пришла — уехала",
            "full_uz": "Kelmadi — ketdi",
        },
        _ctx(container),
    )
    assert "is_error" not in out, out
    mocks.dispatcher.cancel_send.assert_awaited_once_with(9, reason="closed_by_manager")
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["kind"] == "analysis"
    assert payload["reason_code"] == "no_show"
    assert payload["cancel_date"] == "2026-07-12"
    assert payload["supersedes_send_id"] == 9
    assert payload["full_ru"] == "Не пришла — уехала"


async def test_close_after_lab_no_show_needs_no_live_send(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    from apps.potential.models.analyses_state import AnalysesState

    card = _card(kind=TrackBStageKind.CLOSED_NEGATIVE)
    card.analyses = AnalysesState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 7, 11),
        closed_reason_code="lab_no_show",
        send_id=9,
    )
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["close_send"].run(
        {"full_ru": "уехала", "full_uz": "ketdi"},
        _ctx(container),
    )
    assert "is_error" not in out, out
    mocks.dispatcher.cancel_send.assert_not_awaited()  # stage already closed
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["supersedes_send_id"] == 9


async def test_close_requires_full_texts(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    out = await tools["close_send"].run({"full_ru": "", "full_uz": ""}, _ctx(container))
    assert out.get("is_error") is True
    mocks.events.append.assert_not_awaited()


async def test_close_refuses_when_nothing_to_close(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY)
    out = await tools["close_send"].run(
        {"full_ru": "x", "full_uz": "y"}, _ctx(container)
    )
    assert "refused" in out["content"][0]["text"]


async def test_close_refuses_while_doctor_verdict_pending(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # ф4 seatbelt: a girl awaiting a doctor's conclusion cannot be closed — the
    # refusal fires BEFORE any write (no ACTION_CANCELLED event).
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.doctor_1st.awaiting_conclusion = True
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["close_send"].run(
        {"full_ru": "x", "full_uz": "y"}, _ctx(container)
    )
    text = out["content"][0]["text"]
    assert "Ждём заключение 1-го врача" in text
    mocks.events.append.assert_not_called()  # nothing written


# ---- 1d Task 12: deliver_to_topic + mark_messages_seen ------------------------


def _lab_msg_event(ev_id: int, *, direction: str) -> Any:
    from datetime import UTC, datetime

    from apps.potential.models.candidate_event import CandidateEvent

    return CandidateEvent(
        id=ev_id,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={"direction": direction, "section": "analyses", "text_uz": "x"},
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=1,
    )


async def test_deliver_resolves_active_send_topic(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.deliver.return_value = 333
    out = await tools["deliver_to_topic"].run(
        {"text_uz": "Qachon keladi?", "text_ru": "Когда?"},
        _ctx(container),
    )
    assert "is_error" not in out, out
    deliver_kwargs = mocks.dispatcher.deliver.await_args.kwargs
    assert deliver_kwargs["lab_id"] == 1
    assert deliver_kwargs["send_id"] == 9
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["direction"] == "manager"
    assert payload["topic_message_id"] == 333
    assert payload["text_uz"] == "Qachon keladi?"


async def test_deliver_prefixes_manager_name(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.deliver.return_value = 333
    await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, _ctx(container))
    text = mocks.dispatcher.deliver.await_args.kwargs["text_uz"]
    # F2-45: the manager's words reach the lab topic as composed speech —
    # 👩‍💼 + the bold managers-row pseudonym + blank line + the question.
    assert text == compose_relayed_speech(SpeakerRole.MANAGER, "Дана", "Savol?")


async def test_deliver_before_dispatch_names_the_send_first_path(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Post-work rename+reword: the old refusal told the brain to «specify a
    # lab» — an argument fix-3 removed from both schemas. The refusal now
    # names the real path (her topic is born with the dispatch).
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY)
    out = await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, _ctx(container))
    assert "refused" in out["content"][0]["text"]
    assert "send her to the lab first" in out["content"][0]["text"]
    mocks.dispatcher.deliver.assert_not_awaited()


# ---- lab-one §4.8: the first accepted analysis walls reschedule + close ----


async def test_reschedule_is_walled_after_the_first_accepted_analysis(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _active_card()  # carries the SENT_TO_LAB row the tool resolves first
    card.events = [*card.events, _accept_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["reschedule_send"].run(
        {"new_date": "2026-08-15", "full_ru": "причина", "full_uz": "sabab"},
        _ctx(container),
    )

    assert ProducerMsg.RESCHEDULE_AFTER_PRIMARIES in out["content"][0]["text"]
    mocks.events.append.assert_not_awaited()
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_close_is_walled_after_the_first_accepted_analysis(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.events = [_accept_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["close_send"].run(
        {"full_ru": "причина", "full_uz": "sabab"}, _ctx(container)
    )

    assert ProducerMsg.CLOSE_AFTER_PRIMARIES in out["content"][0]["text"]
    mocks.events.append.assert_not_awaited()
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_the_escape_survives_before_the_boundary(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """The owner's «пришла, но сдача сорвалась» escape: with NO accepted
    analysis both tools still work, arrival or not."""
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.events = []
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["close_send"].run(
        {"full_ru": "причина", "full_uz": "sabab"}, _ctx(container)
    )

    assert ProducerMsg.CLOSE_AFTER_PRIMARIES not in out["content"][0]["text"]


async def test_a_new_cycle_reopens_the_wall(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """`compute_primaries` resets on ADDED_TO_PIPELINE — a girl re-entering the
    pipeline is reschedulable again."""
    card = _card(kind=TrackBStageKind.ACTIVE)
    card.events = [_accept_event(), _added_to_pipeline()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["close_send"].run(
        {"full_ru": "причина", "full_uz": "sabab"}, _ctx(container)
    )

    assert ProducerMsg.CLOSE_AFTER_PRIMARIES not in out["content"][0]["text"]


async def test_deliver_to_topic_refuses_a_closed_lab_channel(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """lab-one §4.4: the sweep ended this channel — the tool refuses and writes
    no event; a new dispatch opens a fresh one."""
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.deliver.side_effect = LabChannelClosedError("gone")
    out = await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, _ctx(container))
    assert ProducerMsg.LAB_CHANNEL_CLOSED in out["content"][0]["text"]
    mocks.events.append.assert_not_awaited()


async def test_deliver_refuses_a_girl_who_was_never_dispatched(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-3 §4.19 (owner): her topic is born with her dispatch, and General is
    # board-only — so before the send there is nowhere to deliver.
    mocks.dispatcher.deliver.return_value = 334
    out = await tools["deliver_to_topic"].run(
        {"text_uz": "Umumiy savol"}, _ctx(container)
    )
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.deliver.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_deliver_sets_deliver_committed_signal(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.deliver.return_value = 333
    ctx = _ctx(container)
    await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, ctx)
    assert ctx.signals.deliver_committed is True


async def test_deliver_signal_set_even_when_event_append_crashes(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # fix-4 §4.1 grill §5.9: delivered = truth even if the append crashes —
    # the signal is set BEFORE the append, so the confirm still resolves ok.
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.deliver.return_value = 333
    mocks.events.append.side_effect = RuntimeError("db down")
    ctx = _ctx(container)  # girl-bound (contact_id set by the harness)
    with pytest.raises(RuntimeError):
        await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, ctx)
    assert ctx.signals.deliver_committed is True


async def test_deliver_requires_confirmed(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["deliver_to_topic"].run(
        {"text_uz": "Savol?"},
        _ctx(container, confirmed=False),
    )
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]


def test_the_brain_can_no_longer_mark_anything_read(
    tools: dict[str, Any],
) -> None:
    """fix-2 (design §4.10, grill §5.6): `mark_messages_seen` is RETIRED.
    Leaving it alive lets the brain wipe the manager's badges silently — and
    reading now belongs to her read button on the thread, which is the only
    thing that appends CONVERSATION_READ."""
    assert "mark_messages_seen" not in tools


# ---- 1d Task 13: photo whitelist + record_identity_pending --------------------


async def test_search_whitelists_photo_ids(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # C13: every returned match's passport photo id joins ToolSignals — the
    # engine persists them into the [[PHOTO:]] whitelist.
    mocks.identity.search.return_value = [
        IdentityCandidate(
            contact_id=7,
            name="Другая",
            dob=None,
            in_trash=False,
            matched_on=("passport_no",),
            passport_file_id="tg-old-passport",
        )
    ]
    ctx = _ctx(container)
    out = await tools["search_identity"].run({"passport_no": "AB1234567"}, ctx)
    assert "is_error" not in out
    assert ctx.signals.photo_file_ids == ["tg-old-passport"]


async def test_record_identity_answer_refuted_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "refuted", "matched_on": ["passport_no"]},
        _ctx(container, confirmed=False),  # NOT confirm-gated
    )
    assert "recorded" in out["content"][0]["text"]
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.IDENTITY_REFUTED
    assert kwargs["payload"] == {
        "dialog_id": None,  # ф2 two-way link
        "other_contact_id": 55,
        "matched_on": ["passport_no"],
    }


async def test_record_identity_answer_pending_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "pending"}, _ctx(container, confirmed=False)
    )
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.IDENTITY_CHECK_PENDING
    assert kwargs["payload"] == {
        "dialog_id": None,  # ф2 two-way link
        "other_contact_id": 55,
        "matched_on": [],
    }


async def test_record_identity_answer_bad_answer_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "maybe"}, _ctx(container)
    )
    assert out.get("is_error") is True
    mocks.events.append.assert_not_awaited()


# ---- 1d Task 16: surrogate-40 age gate (§D-4.13) -------------------------------

_FROZEN_TODAY = date(2026, 7, 9)


def _frozen_age_clock() -> Any:
    return patch(
        "apps.potential.mcp_producer_tools.business_today",
        return_value=_FROZEN_TODAY,
    )


async def test_send_to_lab_refuses_over_40_any_program(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Passport DOB → 42: EVERY program refuses, not just donor ones.
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(1984, 1, 1)
    )
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(
            _send_args(program="surrogate"), _ctx(container)
        )
    assert "refused" in out["content"][0]["text"]
    assert "42" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_anketa_age_over_40_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(dob=None)
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY, age=41)
    with _frozen_age_clock():
        out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "refused" in out["content"][0]["text"]


async def test_reschedule_refuses_over_40(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _active_card()
    card.contact.age = 24
    mocks.fetcher.fetch_card.return_value = card
    mocks.passports.get.return_value = _passport_row(dob=date(1984, 1, 1))
    with _frozen_age_clock():
        out = await tools["reschedule_send"].run(
            {"new_date": "2026-07-15"}, _ctx(container)
        )
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_set_switch_program_refuses_over_40(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = _passport_row(
        dob=date(1984, 1, 1)
    )
    with _frozen_age_clock():
        out = await tools["set_switch_program"].run(
            {"program": "surrogate"}, _ctx(container)
        )
    assert "refused" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


# ---- finding #1: contact_id is CODE-supplied (ToolContext), never a model arg


_CONTACT_SCOPED_TOOLS = (
    "send_to_lab",
    "link_by_passport",
    "set_switch_program",
    "reschedule_send",
    "close_send",
    "search_identity",
    "record_identity_answer",
)


def test_no_producer_schema_carries_contact_id(tools: dict[str, Any]) -> None:
    """Drift-lock (finding #1): the girl's id must NEVER return to a model
    schema — a brain-guessed id FK-crashed on 0 and could write to ANOTHER
    girl. `linked_contact_id` / `other_contact_id` (a real brain decision:
    WHICH other card matched) stay model args and are exempt."""
    for name, tool in tools.items():
        props = tool.input_schema.get("properties", {})
        required = tool.input_schema.get("required", [])
        assert "contact_id" not in props, f"{name} re-grew contact_id in properties"
        assert "contact_id" not in required, f"{name} re-grew contact_id in required"


@pytest.mark.parametrize("tool_name", _CONTACT_SCOPED_TOOLS)
async def test_tools_refuse_without_ctx_contact(
    tool_name: str, tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """ctx.contact_id=None (outside a girl's dialog / lost FSM scratch) →
    a loud error result, ZERO writes — never a guessed/defaulted id."""
    out = await tools[tool_name].run(
        {"text_uz": "x"}, _ctx(container, contact_id=None, file_id="F1")
    )
    assert out.get("is_error") is True, (tool_name, out)
    assert "no girl in the dialog context" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()
    mocks.apply.apply.assert_not_awaited()


async def test_stray_args_contact_id_is_ignored(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """A prompt-injected args contact_id (e.g. «отправь девушку 999») must be
    IGNORED — the write goes to ctx.contact_id, the girl whose card is open."""
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.EMPTY)
    out = await tools["send_to_lab"].run(
        _send_args(contact_id=999), _ctx(container, contact_id=101)
    )
    assert "sent" in out["content"][0]["text"]
    assert mocks.dispatcher.create_send.await_args.kwargs["contact_id"] == 101


async def test_send_to_lab_stamps_plan_step_with_code_resolved_verdict_id(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """ф6 T11 / f7 T14: the brain-passed number is the CONTINUOUS shown index —
    resolved through compute_verdict_plan to the step's OWN verdict id + its
    ORIGINAL order."""
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_plan_ev(5, "surrogate_verdict", steps=2)]
    mocks.fetcher.fetch_card.return_value = card
    await tools["send_to_lab"].run(_send_args(plan_step=2), _ctx(container))
    ev = _sent_call(mocks)
    assert ev["payload"]["verdict_event_id"] == 5
    assert ev["payload"]["plan_step"] == 2


async def test_send_to_lab_plan_step_ignored_without_verdict(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = []  # no verdict on file → the arg is ignored, never refused
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["send_to_lab"].run(_send_args(plan_step=2), _ctx(container))
    assert "is_error" not in out
    ev = _sent_call(mocks)
    assert "verdict_event_id" not in ev["payload"]
    assert "plan_step" not in ev["payload"]


def _plan_ev(eid: int, duty: str, *, steps: int) -> Any:
    from datetime import UTC as _UTC

    from apps.potential.models.candidate_event import CandidateEvent

    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_VERDICT,
        payload={
            "duty": duty,
            "kind": "cure_first",
            "plan": [
                {
                    "order": n,
                    "step": "analyses",
                    "text_ru": f"step {n}",
                    "text_uz": "",
                    "closing": False,
                }
                for n in range(1, steps + 1)
            ],
        },
        created_at=datetime(2026, 7, 16, tzinfo=_UTC),
        created_by=1,
    )


def test_resolve_plan_stamp_maps_continuous_index_across_doctors() -> None:
    # f7 T14 bug #1: d1 has 2 shown steps, d2 has 1 — the continuous index 3 is
    # d2's step: ITS verdict id (7) + its ORIGINAL order (1), not the global max.
    from apps.potential.mcp_producer_tools import _resolve_plan_stamp

    events = [
        _plan_ev(5, "surrogate_verdict", steps=2),
        _plan_ev(7, "donor_verdict", steps=1),
    ]
    stamp = _resolve_plan_stamp({"plan_step": 3}, events, contact_id=101, telegram_id=1)
    # primary-and-transition §4.7: the stamp now also names the doctor who
    # ORDERED the step, so his collected round comes back to him (G6).
    assert stamp == {
        "verdict_event_id": 7,
        "plan_step": 1,
        "ordered_duty": "donor_verdict",
    }


def test_resolve_plan_stamp_out_of_range_is_ignored() -> None:
    from apps.potential.mcp_producer_tools import _resolve_plan_stamp

    events = [_plan_ev(5, "surrogate_verdict", steps=2)]
    assert (
        _resolve_plan_stamp({"plan_step": 9}, events, contact_id=101, telegram_id=1)
        == {}
    )


# -- deliver_to_doctor (f7 §4.11) --------------------------------------------


async def test_deliver_to_doctor_routes_duty_and_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["deliver_to_doctor"].run(
        {"text_ru": "Когда ей можно повторно?", "doctor": 2},
        _ctx(container),
    )
    assert "is_error" not in out, out
    kw = mocks.doctor_dispatcher.deliver_manager_message.await_args.kwargs
    assert kw["duty"] == "donor_verdict"
    assert kw["contact_id"] == 101
    assert kw["text_ru"] == "Когда ей можно повторно?"
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["direction"] == "manager"
    assert payload["section"] == "doctor"
    assert payload["topic_message_id"] == 909
    assert payload["group_key"] == 909
    assert payload["answers_topic_message_id"] is None


async def test_deliver_to_doctor_no_case_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.doctor_dispatcher.deliver_manager_message.side_effect = (
        DoctorCaseNotFoundError("no case")
    )
    out = await tools["deliver_to_doctor"].run(
        {"text_ru": "Вопрос", "doctor": 1}, _ctx(container)
    )
    # the module convention: refusals are brain-facing TEXT directives
    assert ProducerMsg.DOCTOR_NOT_REACHED in str(out["content"][0]["text"])
    mocks.events.append.assert_not_awaited()


async def test_deliver_to_doctor_not_confirmed_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["deliver_to_doctor"].run(
        {"text_ru": "Вопрос", "doctor": 1}, _ctx(container, confirmed=False)
    )
    assert out.get("is_error")
    mocks.doctor_dispatcher.deliver_manager_message.assert_not_awaited()


# f9 §4.7 (post-work gap: the pre-entry-deny gate was tested only at its
# ask_doctor call site — these pin the other two `_program_gate` callers).
def _pre_entry_deny_events(program: str) -> list[Any]:
    from apps.potential.models.candidate_event import CandidateEvent

    return [
        CandidateEvent(
            id=11,
            contact_id=101,
            event_type=EventType.PRE_ENTRY_DECISION,
            payload={"question_event_id": 10, "program": program, "answer": "no"},
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
            created_by=555,
        )
    ]


async def test_deliver_to_doctor_ignores_a_standing_refusal(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # G4, the lift path: free correspondence is NEVER gated — her wish must
    # reach the very doctor whose program is closed, or he could never lift
    # his own ruling. A gate added here would break the design's one escape.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = _pre_entry_deny_events("surrogate")
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["deliver_to_doctor"].run(
        {"text_ru": "она просит пересмотра", "doctor": 1}, _ctx(container)
    )
    assert "is_error" not in out, out
    mocks.doctor_dispatcher.deliver_manager_message.assert_awaited()


async def test_send_to_lab_refused_after_a_surrogate_pre_entry_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = _pre_entry_deny_events("surrogate")
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert ProducerMsg.SURROGATE_DENIED_PRE_ENTRY in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_refused_after_a_donor_pre_entry_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = _pre_entry_deny_events("donor")
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))
    assert ProducerMsg.DONOR_DENIED_PRE_ENTRY in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_set_switch_program_refused_after_a_surrogate_pre_entry_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = _pre_entry_deny_events("surrogate")
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["set_switch_program"].run(
        {"program": "surrogate"}, _ctx(container)
    )
    assert ProducerMsg.SURROGATE_DENIED_PRE_ENTRY in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_set_switch_program_refused_after_a_donor_pre_entry_deny(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = _pre_entry_deny_events("donor")
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["set_switch_program"].run({"program": "donor"}, _ctx(container))
    assert ProducerMsg.DONOR_DENIED_PRE_ENTRY in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


# ---- fix-1 T9: passport intake normalizes ANY transport (F2-28) ---------------


def _doc_ctx(container: AsyncContainer) -> ToolContext:
    """A ctx whose passport arrived as an uncompressed DOCUMENT."""
    return ToolContext(
        telegram_id=777,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
        file_id="document_9",
        file_kind="document",
        confirmed=True,
        contact_id=101,
    )


async def test_document_passport_is_reuploaded_as_photo(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """F2-28 owner verbatim: «бот обязан принять паспорт в любом виде —
    фоткой, файлом, как угодно — и дальше сам разобраться»."""
    mocks.files.by_telegram_file_id.return_value = MagicMock(id=33, mime="image/png")
    ctx = _doc_ctx(container)
    cast(AsyncMock, ctx.bot.get_file).return_value = MagicMock(file_path="p")
    sent = MagicMock(message_id=5)
    sent.photo = [MagicMock(file_id="photo_fresh")]
    cast(AsyncMock, ctx.bot.send_photo).return_value = sent

    await tools["link_by_passport"].run(_link_args(), ctx)

    assert mocks.apply.apply.await_args.kwargs["telegram_file_id"] == "photo_fresh"
    cast(AsyncMock, ctx.bot.delete_message).assert_awaited()  # the flash is removed


async def test_non_image_document_keeps_its_id_with_warning(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Post-work repair: this used to pass mime="application/pdf", which since
    # fix-3 exercises the PDF-render branch (and only "passed" because the
    # unconfigured download mock yielded empty bytes) — a genuinely non-image,
    # non-PDF mime is refused OUTRIGHT, before any download.
    mocks.files.by_telegram_file_id.return_value = MagicMock(id=33, mime="audio/mpeg")
    ctx = _doc_ctx(container)

    with structlog.testing.capture_logs() as logs:
        await tools["link_by_passport"].run(_link_args(), ctx)

    assert mocks.apply.apply.await_args.kwargs["telegram_file_id"] == "document_9"
    assert any(
        e["event"] == "passport_photo_normalize_failed"
        and e.get("reason") == "non_image_mime"
        for e in logs
    )
    cast(AsyncMock, ctx.bot.send_photo).assert_not_awaited()
    cast(AsyncMock, ctx.bot.download).assert_not_awaited()


async def test_a_pdf_passport_is_rendered_into_the_stored_photo(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """fix-3 §4.4 (owner: «на карточке паспорт должен быть фото»): a PDF scan's
    FIRST PAGE becomes the stored photo id — real PDF bytes through the real
    renderer, not a mocked degrade."""
    from tests.libs.files.test_pdf_preview import _PDF

    mocks.files.by_telegram_file_id.return_value = MagicMock(
        id=33, mime="application/pdf"
    )
    ctx = _doc_ctx(container)
    cast(AsyncMock, ctx.bot.get_file).return_value = MagicMock(file_path="p")

    async def _download(file: Any, destination: Any) -> None:
        del file
        destination.write(_PDF)

    cast(AsyncMock, ctx.bot.download).side_effect = _download
    sent = MagicMock(message_id=5)
    sent.photo = [MagicMock(file_id="photo_fresh")]
    cast(AsyncMock, ctx.bot.send_photo).return_value = sent

    await tools["link_by_passport"].run(_link_args(), ctx)

    assert mocks.apply.apply.await_args.kwargs["telegram_file_id"] == "photo_fresh"
    send_call = cast(AsyncMock, ctx.bot.send_photo).await_args
    assert send_call is not None
    uploaded = send_call.kwargs["photo"]
    assert uploaded.data[:3] == b"\xff\xd8\xff"  # a rendered JPEG, not the PDF


async def test_reupload_refusal_degrades_to_the_original_id(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """A Telegram refusal must never block the save (degrade, log)."""
    mocks.files.by_telegram_file_id.return_value = MagicMock(id=33, mime="image/jpeg")
    ctx = _doc_ctx(container)
    cast(AsyncMock, ctx.bot.get_file).return_value = MagicMock(file_path="p")
    cast(AsyncMock, ctx.bot.send_photo).side_effect = TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="PHOTO_INVALID_DIMENSIONS",
    )

    await tools["link_by_passport"].run(_link_args(), ctx)

    assert mocks.apply.apply.await_args.kwargs["telegram_file_id"] == "document_9"


async def test_photo_passport_is_untouched(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    ctx = ToolContext(
        telegram_id=777,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
        file_id="photo_1",
        file_kind="photo",
        confirmed=True,
        contact_id=101,
    )

    await tools["link_by_passport"].run(_link_args(), ctx)

    cast(AsyncMock, ctx.bot.send_photo).assert_not_awaited()
    assert mocks.apply.apply.await_args.kwargs["telegram_file_id"] == "photo_1"


# ---- fix-3 §4.6: staged tool calls — validate on compose, commit on ✅ --------


async def test_unconfirmed_send_to_lab_stages_instead_of_refusing(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    staging = _Staging()
    out = await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "send_to_lab", "args": _send_args()}]
    mocks.dispatcher.create_send.assert_not_awaited()  # no side effect on compose
    mocks.events.append.assert_not_awaited()


async def test_unconfirmed_send_to_lab_with_an_active_send_refuses_before_staging(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The whole point of staging: the seatbelts fire on the COMPOSE turn, so a
    # refusal reaches the manager BEFORE a confirm is shown.
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.ACTIVE)
    staging = _Staging()

    out = await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=False, staging=staging)
    )

    assert "refused" in out["content"][0]["text"]
    assert staging.items == []


async def test_unconfirmed_link_by_passport_stages_and_touches_nothing(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    staging = _Staging()
    out = await tools["link_by_passport"].run(
        _link_args(),
        _ctx(container, file_id="tg-passport-1", confirmed=False, staging=staging),
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "link_by_passport", "args": _link_args()}]
    mocks.apply.apply.assert_not_awaited()


async def test_unconfirmed_set_switch_program_stages(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    staging = _Staging()
    out = await tools["set_switch_program"].run(
        {"program": "surrogate"}, _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [
        {"tool": "set_switch_program", "args": {"program": "surrogate"}}
    ]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_unconfirmed_reschedule_stages_without_cancelling(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    staging = _Staging()
    args = {"new_date": "2026-07-15", "full_ru": "перенесла", "full_uz": "ko'chirdi"}

    out = await tools["reschedule_send"].run(
        args, _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "reschedule_send", "args": args}]
    mocks.dispatcher.cancel_send.assert_not_awaited()


async def test_unconfirmed_close_send_stages_without_cancelling(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    staging = _Staging()
    args = {"full_ru": "не пришла", "full_uz": "kelmadi"}

    out = await tools["close_send"].run(
        args, _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "close_send", "args": args}]
    mocks.dispatcher.cancel_send.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_unconfirmed_deliver_to_topic_stages_without_posting(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _active_card()
    staging = _Staging()

    out = await tools["deliver_to_topic"].run(
        {"text_uz": "Savol?"}, _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [
        {"tool": "deliver_to_topic", "args": {"text_uz": "Savol?"}}
    ]
    mocks.dispatcher.deliver.assert_not_awaited()


async def test_unconfirmed_deliver_to_doctor_stages_without_posting(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    staging = _Staging()
    args = {"text_ru": "Вопрос", "doctor": 1}

    out = await tools["deliver_to_doctor"].run(
        args, _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "deliver_to_doctor", "args": args}]
    mocks.doctor_dispatcher.deliver_manager_message.assert_not_awaited()


async def test_a_tool_without_a_staging_store_keeps_the_hard_refusal(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Staging is OPT-IN per surface (grill §5.11): flipping the meaning of
    # `confirmed=False` globally would make a future write tool COMMIT on a
    # compose turn by omission.
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container, confirmed=False))

    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_a_confirmed_turn_commits_and_stages_nothing(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # The press re-runs the tool body with confirmed=True — byte-identical to
    # today's behaviour, and nothing is parked a second time.
    staging = _Staging()

    await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=True, staging=staging)
    )

    mocks.dispatcher.create_send.assert_awaited_once()
    assert staging.items == []


# ---- primary-and-transition T7: the standing surrogate refusal (§4.5) -------


def _surrogate_reject_event(*, eid: int = 600) -> CandidateEvent:
    """The 1st doctor's standing refusal of the surrogate program."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "surrogate_verdict", "kind": "rejected"},
        created_at=datetime(2026, 7, 1, tzinfo=UTC),
        created_by=0,
    )


def _surrogate_approve_event(*, eid: int = 601) -> CandidateEvent:
    """The lift: a NEWER ruling from the same doctor re-opens the door."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "surrogate_verdict", "kind": "approved"},
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=0,
    )


def _donor_reject_event(*, eid: int = 602) -> CandidateEvent:
    """Design change 5: the CROSS-verdict — the donor-side doctor closed her
    even off a PARTIAL panel, so donor programs are blocked too."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_VERDICT,
        payload={"duty": "donor_verdict", "kind": "rejected"},
        created_at=datetime(2026, 7, 1, tzinfo=UTC),
        created_by=0,
    )


@pytest.mark.parametrize("program", ["surrogate", "surrogate_donor"])
async def test_a_standing_refusal_closes_the_whole_surrogate_family(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks, program: str
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_surrogate_reject_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(_send_args(program=program), _ctx(container))

    assert ProducerMsg.SURROGATE_REJECTED_FINAL in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_a_surrogate_refusal_leaves_the_donor_try_open(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # §4.5: the donor-try path is untouched — a girl refused for surrogacy may
    # still be dispatched as a donor.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_surrogate_reject_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))

    assert "sent: send_id=9" in out["content"][0]["text"]


async def test_a_standing_refusal_also_closes_the_switch(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_surrogate_reject_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "full_ru": "хочет", "full_uz": "xohlaydi"},
        _ctx(container),
    )

    assert ProducerMsg.SURROGATE_REJECTED_FINAL in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_a_newer_approval_reopens_the_surrogate_door(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Grill G4: an unliftable block is a bug — the doctor's own newer ruling is
    # the way back, and it must actually work.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_surrogate_reject_event(), _surrogate_approve_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(
        _send_args(program="surrogate"), _ctx(container)
    )

    assert "sent: send_id=9" in out["content"][0]["text"]


async def test_a_donor_cross_verdict_still_blocks_the_donor_family(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Design change 5 is "verified, not new code": the shipped donor gate
    # already refuses on a cross-verdict pronounced off a PARTIAL panel.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.events = [_donor_reject_event()]
    mocks.fetcher.fetch_card.return_value = card

    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))

    assert ProducerMsg.DONOR_REJECTED_FINAL in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


# ---- primary-and-transition T9: the carry-forward top-up (§4.6) ------------


async def test_a_post_boundary_send_carries_the_last_accepted_round(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # §4.6 / C12: a second round is a top-up — she already gave those items, so
    # the lab collects the diff. True for a same-program retake too.
    card = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    card.contact.program_type = "surrogate_donor"
    card.events = [_accept_event(send_id=5)]
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(
        _send_args(program="surrogate_donor"), _ctx(container)
    )

    assert mocks.dispatcher.create_send.await_args.kwargs["carry_from_send_id"] == 5
    assert _sent_call(mocks)["payload"]["carry_from_send_id"] == 5


async def test_a_first_round_carries_nothing(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Additive-only discipline (database.md §20): no accepts → no key at all.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(_send_args(program="surrogate"), _ctx(container))

    assert mocks.dispatcher.create_send.await_args.kwargs["carry_from_send_id"] is None
    assert "carry_from_send_id" not in _sent_call(mocks)["payload"]


# ---- primary-and-transition T10: the ordering stamp (§4.7) -----------------


def _doctor_switch_event(
    *, prev: str, new: str, decided_by: str = "doctor", eid: int = 610
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.PROGRAM_SWITCHED,
        payload={"program": new, "prev_program": prev, "decided_by": decided_by},
        created_at=datetime(2026, 8, 1, tzinfo=UTC),
        created_by=0,
    )


async def test_a_plan_step_send_is_stamped_with_the_ordering_doctors_duty(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # §4.7: a send executing the 2nd doctor's plan step belongs to HIM, even
    # though her program would route it to the 1st.
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    card.events = [_plan_ev(90, "donor_verdict", steps=1)]
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(
        _send_args(program="surrogate", plan_step=1), _ctx(container)
    )

    payload = _sent_call(mocks)["payload"]
    assert payload["ordered_duty"] == "donor_verdict"
    assert payload["verdict_event_id"] == 90
    assert payload["plan_step"] == 1


async def test_a_transition_send_is_stamped_with_the_added_sides_duty(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # A doctor-authorized surrogate → surrogate_donor transition ADDS the donor
    # component, so the collected round is the 2nd doctor's first look at her.
    card = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    card.contact.program_type = "surrogate_donor"
    card.events = [
        _accept_event(send_id=5),
        _doctor_switch_event(prev="surrogate", new="surrogate_donor"),
    ]
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(
        _send_args(program="surrogate_donor"), _ctx(container)
    )

    assert _sent_call(mocks)["payload"]["ordered_duty"] == "donor_verdict"


async def test_a_plain_primaries_send_carries_no_ordered_duty(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(_send_args(program="surrogate"), _ctx(container))

    assert "ordered_duty" not in _sent_call(mocks)["payload"]


async def test_a_manager_decided_switch_never_stamps_a_duty(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Only the DOCTOR orders a transition — a manager-decided switch is not an
    # order, so the round keeps today's program-based routing.
    card = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    card.contact.program_type = "surrogate_donor"
    card.events = [
        _accept_event(send_id=5),
        _doctor_switch_event(
            prev="surrogate", new="surrogate_donor", decided_by="manager"
        ),
    ]
    mocks.fetcher.fetch_card.return_value = card

    await tools["send_to_lab"].run(
        _send_args(program="surrogate_donor"), _ctx(container)
    )

    assert "ordered_duty" not in _sent_call(mocks)["payload"]


async def test_a_rescheduled_top_up_keeps_its_ordering_duty(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # C10: the copy never re-derives the duty, so the ordering doctor of a
    # moved visit is still the doctor who ordered it.
    card = _active_card()
    card.events[0].payload["ordered_duty"] = "donor_verdict"
    mocks.fetcher.fetch_card.return_value = card
    mocks.dispatcher.create_send.return_value = 12

    await tools["reschedule_send"].run(
        {
            "new_date": "2026-07-15",
            "full_ru": "перенесла",
            "full_uz": "ko'chirdi",
        },
        _ctx(container),
    )

    assert mocks.events.append.await_args.kwargs["payload"]["ordered_duty"] == (
        "donor_verdict"
    )


async def test_a_rescheduled_send_keeps_its_doctor_plan_mark(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Owner 2026-08-01 «это чиним обязательно»: without the carry, a doctor's
    # plan step rendered "not started" forever after a reschedule.
    card = _active_card()
    card.events[0].payload["verdict_event_id"] = 5
    card.events[0].payload["plan_step"] = 1
    mocks.fetcher.fetch_card.return_value = card
    mocks.dispatcher.create_send.return_value = 12

    await tools["reschedule_send"].run(
        {"new_date": "2026-07-15", "full_ru": "перенесла", "full_uz": "ko'chirdi"},
        _ctx(container),
    )

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["verdict_event_id"] == 5
    assert payload["plan_step"] == 1


async def test_a_reschedule_without_a_mark_invents_none(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # Additive-only: a previous payload WITHOUT the mark yields one without it.
    mocks.fetcher.fetch_card.return_value = _active_card()
    mocks.dispatcher.create_send.return_value = 12

    await tools["reschedule_send"].run(
        {"new_date": "2026-07-15", "full_ru": "перенесла", "full_uz": "ko'chirdi"},
        _ctx(container),
    )

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert "ordered_duty" not in payload
    assert "verdict_event_id" not in payload
    assert "plan_step" not in payload


def test_producer_msg_prefixes_cannot_typo() -> None:
    """The ProducerMsg docstring convention — `error:` = malformed call,
    `refused:` = business gate, anything else = success — is machine-read by
    the brain. A typo'd prefix (`refuse:`/`err:`) silently changes a message's
    category, so every constant that starts down one of the two prefixes must
    spell it exactly (post-work type-design review)."""
    for name, value in vars(ProducerMsg).items():
        if name.startswith("_") or not isinstance(value, str):
            continue
        if value.startswith(("err", "Err")):
            assert value.startswith("error: "), name
        if value.startswith(("refus", "Refus")):
            assert value.startswith("refused: "), name

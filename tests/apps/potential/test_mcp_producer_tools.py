"""Producer MCP tools (1c §4.5) — 4 tools with CODE seatbelts. Mock at the
service boundary (the seatbelt ORDER is the unit under test); deps resolved by
the tools via a fresh request sub-container (C15)."""

from __future__ import annotations

import importlib
from datetime import date
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.lab_partners_reader import LabPartnersReader, LabRow
from apps.potential.repositories.passport_repo import (
    PassportRecord,
    PassportRepository,
)
from apps.potential.repositories.protocols import EventWriter
from apps.potential.services.identity_search import (
    IdentityCandidate,
    IdentitySearchService,
)
from apps.potential.services.passport_service import PassportApplyService
from apps.potential.services.protocols import CardFetcher, ProgramTypeSetter
from libs.files.repo import FilesRepository
from libs.lab_link import LabDispatcher, LabNotLoadedError
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.llm.mcp.server import build_assistant_server
from libs.models.enums import Surface


class _Mocks:
    def __init__(self) -> None:
        self.fetcher = AsyncMock()
        self.passports = AsyncMock(spec=PassportRepository)
        self.apply = AsyncMock(spec=PassportApplyService)
        self.labs = AsyncMock(spec=LabPartnersReader)
        self.identity = AsyncMock(spec=IdentitySearchService)
        self.events = AsyncMock()
        self.setter = AsyncMock()
        self.dispatcher = AsyncMock()
        self.files = AsyncMock(spec=FilesRepository)


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def passports(self) -> PassportRepository:
        return self._m.passports  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def apply(self) -> PassportApplyService:
        return self._m.apply  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def labs(self) -> LabPartnersReader:
        return self._m.labs  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def identity(self) -> IdentitySearchService:
        return self._m.identity  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def events(self) -> EventWriter:
        return self._m.events  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def setter(self) -> ProgramTypeSetter:
        return self._m.setter  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def dispatcher(self) -> LabDispatcher:
        return self._m.dispatcher  # type: ignore[no-any-return]

    @provide(scope=Scope.REQUEST)
    def files(self) -> FilesRepository:
        return self._m.files  # type: ignore[no-any-return]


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
    )


def _card(*, kind: TrackBStageKind, age: int | None = 24) -> MagicMock:
    card = MagicMock()
    card.analyses.kind = kind
    card.contact.age = age
    card.contact.date_of_birth = None
    card.contact.program_type = None
    card.events = []  # no donor-rejection in history by default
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
    file_id: str | None = None,
    confirmed: bool = True,
) -> ToolContext:
    # confirmed=True default: these tests exercise the ✅-turn behaviour; the
    # pre-✅ refusal has its own parametrized test below (№16a).
    return ToolContext(
        telegram_id=777,
        role=None,
        bot=AsyncMock(),
        container=container,
        surface=Surface.MANAGER_ANALYSES,
        file_id=file_id,
        confirmed=confirmed,
    )


def _send_args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "contact_id": 101,
        "lab_id": 1,
        "program": "surrogate",
        "appointment_date": "2026-07-10",
        "passport_id": 44,
        "note_uz": "och qoringa",
        "full_ru": "сдаёт завтра",
        "full_uz": "ertaga topshiradi",
    }
    args.update(over)
    return args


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
    mocks.passports.get.return_value = _passport_row(dob=date(1990, 1, 1))
    out = await tools["send_to_lab"].run(_send_args(program="donor"), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_donor_age_unverifiable_refused(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.get.return_value = _passport_row(dob=None)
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
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert out["content"][0]["text"] == "sent: send_id=9"
    kwargs = mocks.dispatcher.create_send.await_args.kwargs
    assert kwargs["passport_file_id"] == "tg-passport-1"
    assert kwargs["passport_name"] == "KARIMOVA AZIZA"
    assert kwargs["appointment_date"] == date(2026, 7, 10)
    ev = mocks.events.append.await_args.kwargs
    assert ev["event_type"] == EventType.SENT_TO_LAB
    assert ev["created_by"] == 777
    assert ev["payload"] == {
        "send_id": 9,
        "lab_id": 1,
        "program": "surrogate",
        "appointment_date": "2026-07-10",
        "is_retake": False,
        "passport_id": 44,
        "full_ru": "сдаёт завтра",
        "full_uz": "ertaga topshiradi",
        "note_uz": "och qoringa",
    }


async def test_send_to_lab_retake_from_closed_fold(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(kind=TrackBStageKind.CLOSED_SUCCESS)
    await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert mocks.events.append.await_args.kwargs["payload"]["is_retake"] is True


def _link_args(**over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "contact_id": 101,
        "surname": "Каримова",
        "given_name": "Азиза",
        "passport_no": "AB1234567",
        "doc_type": "international",
        "dob": "2000-01-02",
    }
    args.update(over)
    return args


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
    await tools["link_by_passport"].run(
        _link_args(
            linked_contact_id=55,
            confirmed_same_name=True,
            matched_on=["passport_no", "dob"],
            confidence="exact",
        ),
        _ctx(container, file_id="tg-passport-1"),
    )
    ev = mocks.events.append.await_args.kwargs
    assert ev["event_type"] == EventType.CONTACT_LINK_SUSPECTED
    assert ev["payload"] == {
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
    out = await tools["set_switch_program"].run(
        {"contact_id": 101, "program": "donor"}, _ctx(container)
    )
    assert "refused" in out["content"][0]["text"]
    mocks.setter.set_program_type.assert_not_awaited()


async def test_set_switch_program_sets(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run(
        {"contact_id": 101, "program": "surrogate"}, _ctx(container)
    )
    assert out["content"][0]["text"] == "program set: surrogate"
    mocks.setter.set_program_type.assert_awaited_once_with(
        contact_id=101, telegram_id=777, program_type="surrogate"
    )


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
        {"contact_id": 101, "passport_no": "AB1234567", "dob": "2000-01-02"},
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
        _send_args(contact_id="not-an-int"), _ctx(container)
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


async def test_send_to_lab_refuses_foreign_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    # [1] ownership: a passport row of ANOTHER contact must never dispatch.
    row = _passport_row(dob=date(2000, 1, 2))
    object.__setattr__(row, "contact_id", 999)
    mocks.passports.get.return_value = row
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "refused" in out["content"][0]["text"]
    assert "another contact" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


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
            {"contact_id": 101, "program": "donor"}, _ctx(container)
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
    mocks.passports.get.return_value = _passport_row(dob=dob)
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
    out = await tools["set_switch_program"].run(
        {"contact_id": 101, "program": "donor"}, _ctx(container)
    )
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
    out = await tools["set_switch_program"].run(
        {"contact_id": 101, "program": "донор"}, _ctx(container)
    )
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


async def test_search_identity_bad_dob_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["search_identity"].run(
        {"contact_id": 101, "passport_no": "AB1234567", "dob": "не знаю"},
        _ctx(container),
    )
    assert out.get("is_error")
    mocks.identity.search.assert_not_awaited()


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
    out = await tools["send_to_lab"].run(
        _send_args(), _ctx(container, confirmed=False)
    )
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
        {"contact_id": 101, "program": "surrogate"},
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
        {"contact_id": 101, "passport_no": "AB1234567"},
        _ctx(container, confirmed=False),
    )
    assert "is_error" not in out
    mocks.identity.search.assert_awaited_once()

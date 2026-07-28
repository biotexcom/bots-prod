"""producer_dialog — the buttonless brain-conducted 🧪 adapter (1c §4.4).

Direct handler invocation with a dishka container of service mocks (the
engine functions are patched at the module seam — the engine itself is
covered by tests/libs/flows/test_brain_dialog.py)."""

from __future__ import annotations

from collections.abc import MutableMapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog.testing
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
    create_producer_dialog_router,
    enter_producer_dialog,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.lab_partners_reader import LabPartnersReader, LabRow
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.repositories.protocols import EventReader, ProgramTypeWriter
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.producer_outcome import ProducerOutcomeService
from apps.potential.services.producer_state import ProducerStateSource
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
)
from libs.core.config import Settings
from libs.doctor_link import DoctorDispatcher
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

_MODULE = "apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog"


class _Mocks:
    def __init__(self, settings: Settings) -> None:
        self.process_manager = AsyncMock(spec=NormalizerProcessManager)
        self.advisor = AsyncMock()
        # The advisor returns an ALREADY-labelled block (production shape) —
        # _first_turn_prompt no longer adds its own HISTORY: header.
        self.advisor.build_advisor_context.return_value = (
            "HISTORY:\nhistory-block\nCURRENT STATE:\nstate-block"
        )
        self.labs = AsyncMock(spec=LabPartnersReader)
        self.labs.active_labs.return_value = [
            LabRow(id=1, name="Zilola", address="Ташкент")
        ]
        self.capture = AsyncMock(spec=FileCaptureService)
        self.events = AsyncMock()
        self.events.get_for_contact.return_value = []
        self.passports = AsyncMock(spec=PassportRepository)
        self.passports.max_id_for_contact.return_value = 0
        self.program = AsyncMock()
        self.program.get_program_type.return_value = None
        self.fetcher = AsyncMock()
        self.session = AsyncMock(spec=RedisPotentialSession)
        # fix-6 T5c: the `doctors:` STATE line reads the registry through the
        # doctor_link port. Default: an UNSEEDED stand — no line at all.
        self.doctor_link = AsyncMock(spec=DoctorDispatcher)
        self.doctor_link.doctor_names.return_value = {}
        self.settings = settings


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def pm(self) -> NormalizerProcessManager:
        return self._m.process_manager

    @provide(scope=Scope.REQUEST)
    def advisor(self) -> AdvisorContextSource:
        return self._m.advisor

    @provide(scope=Scope.REQUEST)
    def labs(self) -> LabPartnersReader:
        return self._m.labs

    @provide(scope=Scope.REQUEST)
    def capture(self) -> FileCaptureService:
        return self._m.capture

    @provide(scope=Scope.REQUEST)
    def events(self) -> EventReader:
        return self._m.events

    @provide(scope=Scope.REQUEST)
    def passports(self) -> PassportRepository:
        return self._m.passports

    @provide(scope=Scope.REQUEST)
    def program(self) -> ProgramTypeWriter:
        return self._m.program

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher

    @provide(scope=Scope.REQUEST)
    def session(self) -> RedisPotentialSession:
        return self._m.session

    @provide(scope=Scope.REQUEST)
    def settings_(self) -> Settings:
        return self._m.settings

    @provide(scope=Scope.REQUEST)
    def doctor_link(self) -> DoctorDispatcher:
        return self._m.doctor_link

    @provide(scope=Scope.REQUEST)
    def producer_state(self) -> ProducerStateSource:
        # The REAL coordinator over the mocked sources — the STATE blocks are
        # composed by shipped code, not stubbed.
        return ProducerStateSource(labs=self._m.labs, doctors=self._m.doctor_link)

    @provide(scope=Scope.REQUEST)
    def outcome(self) -> ProducerOutcomeService:
        # REAL service over the mocks — the C7 outcome arms are exercised, not
        # stubbed (Post-work review: the passport/link arms were untested).
        return ProducerOutcomeService(
            events=self._m.events,
            program=self._m.program,
            passports=self._m.passports,
        )


@pytest.fixture
def mocks(settings: Settings) -> _Mocks:
    return _Mocks(settings)


@pytest.fixture
async def app_container(mocks: _Mocks) -> Any:
    c = make_async_container(_Deps(mocks))
    yield c
    await c.close()


@pytest.fixture
def state() -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=77, user_id=77),
    )


def _manager_row() -> Manager:
    return Manager(
        id=1,
        telegram_id=77,
        pseudonym="M",
        role=ManagerRole.MANAGER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _cb(msg_id: int = 500) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 77
    cb.message.message_id = msg_id
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()  # the instant ✅ toast answers the query directly
    return cb


def _card() -> MagicMock:
    card = MagicMock()
    card.contact.name = "Анна"
    card.contact.age = 24
    card.contact.date_of_birth = None
    card.contact.city = None
    card.contact.program_type = None
    card.unseen_lab_msgs = 0
    card.unseen_doctor_msgs = 0
    return card


def _msg(
    *, text: str | None = "сдаёт на суррогатство завтра", photo: Any = None
) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = 77
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.text = text
    msg.photo = photo
    msg.document = None
    msg.caption = None
    return msg


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _seed_entry(state: FSMContext, bot: AsyncMock) -> None:
    cb = _cb()
    cb.bot = bot
    await enter_producer_dialog(
        cb,
        state,
        101,
        card=_card(),
        bot=bot,
        manager=AsyncMock(spec=NormalizerProcessManager),
    )


async def test_entry_renders_header_prompt_and_single_back(
    state: FSMContext,
) -> None:
    bot = AsyncMock()
    with structlog.testing.capture_logs() as logs:
        await _seed_entry(state, bot)
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    data = await state.get_data()
    assert data["contact_id"] == 101
    assert data["entry_msg_id"] == 500
    assert data["dialog_msg_ids"] == [500]
    call = bot.edit_message_text.call_args
    text = call.args[0]  # edit_message passes text positionally
    assert "Напиши, что сделать, или задай мне вопрос" in text
    kb = call.kwargs["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert labels == ["◀ Назад"]
    assert any(e["event"] == "brain_dialog_started" for e in logs)


async def test_first_text_turn_builds_c16_blocks(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    for block in ("ROLE:", "HISTORY:", "STATE:", "LABS:", "TODAY:", "INPUT:"):
        assert block in prompt, block
    assert "Zilola" in prompt
    assert "сдаёт на суррогатство завтра" in prompt
    # the manager's message id joined the dialog for the eventual collapse
    data = await state.get_data()
    assert 600 in data["dialog_msg_ids"]


async def test_second_turn_sends_input_only(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    await _seed_entry(state, AsyncMock())
    await state.update_data(first_turn_done=True)
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(text="лучше в четверг"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    assert prompt == "INPUT: лучше в четверг"


async def test_photo_captures_before_feeding(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    order: list[str] = []
    mocks.capture.capture.side_effect = lambda **kw: order.append("capture")

    async def _feed(*a: Any, **kw: Any) -> None:
        order.append("feed")

    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    msg = _msg(text=None, photo=[photo_size])
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", _feed):
            await handler(
                msg, state=state, trainee=_manager_row(), dishka_container=req
            )
    assert order == ["capture", "feed"]
    data = await state.get_data()
    assert data["last_file_id"] == "tg-photo-9"


async def test_capture_failure_banners_and_does_not_feed(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    mocks.capture.capture.side_effect = OSError("gcs down and disk full")
    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    msg = _msg(text=None, photo=[photo_size])
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with (
            patch(f"{_MODULE}.feed_input", AsyncMock()) as feed,
            structlog.testing.capture_logs() as logs,
        ):
            await handler(
                msg, state=state, trainee=_manager_row(), dishka_container=req
            )
    feed.assert_not_awaited()
    msg.bot.send_message.assert_awaited_once()
    assert any(e["event"] == "producer_capture_failed" for e in logs)


async def test_confirm_snapshots_then_calls_confirm_turn(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    async with app_container() as req:
        with patch(f"{_MODULE}.confirm_turn", AsyncMock()) as confirm:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    confirm.assert_awaited_once()
    assert confirm.await_args is not None
    outcome_ok = confirm.await_args.kwargs["outcome_ok"]
    # snapshot taken with no events → outcome absent
    assert await outcome_ok() is False
    # a NEW SENT_TO_LAB row after the snapshot → outcome present (C7)
    mocks.events.get_for_contact.return_value = [
        CandidateEvent(
            id=1,
            contact_id=101,
            event_type=EventType.SENT_TO_LAB,
            payload={},
            created_at=datetime(2026, 7, 4, tzinfo=UTC),
            created_by=77,
        )
    ]
    assert await outcome_ok() is True


async def test_on_confirm_toolcontext_confirmed(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    # №16a: ONLY the ✅ turn's ToolContext carries confirmed=True — the write
    # tools refuse on any other turn.
    await _seed_entry(state, AsyncMock())
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    async with app_container() as req:
        with patch(f"{_MODULE}.confirm_turn", AsyncMock()) as confirm:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert confirm.await_args is not None
    assert confirm.await_args.kwargs["tool_context"].confirmed is True


async def test_feed_input_toolcontext_not_confirmed(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    await _seed_entry(state, AsyncMock())
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert feed.await_args is not None
    assert feed.await_args.kwargs["tool_context"].confirmed is False


# ---- Task 3 (1d): the [[FACTS:]] outcome cross-check (№16b) ------------------

_SENT_PAYLOAD = {
    "appointment_date": "2026-07-10",
    "lab_id": 1,
    "program": "surrogate",
}


def _sent_event(payload: dict[str, Any]) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=101,
        event_type=EventType.SENT_TO_LAB,
        payload=payload,
        created_at=datetime(2026, 7, 5, tzinfo=UTC),
        created_by=77,
    )


async def _fake_confirm_turn(deps: Any, **kwargs: Any) -> None:
    # Drives the REAL outcome_ok/on_success closures (the unit under test is
    # the adapter's cross-check, not the engine).
    assert await kwargs["outcome_ok"]() is True
    await kwargs["on_success"]()


async def _run_confirm(
    state: FSMContext, app_container: AsyncContainer
) -> tuple[MagicMock, AsyncMock, list[MutableMapping[str, Any]]]:
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    with (
        patch(f"{_MODULE}.confirm_turn", _fake_confirm_turn),
        patch(f"{_MODULE}.collapse_dialog", AsyncMock()) as collapse,
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    return cb, collapse, logs


async def test_confirm_facts_mismatch_shows_honest_banner(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        confirm_facts='{"appointment_date": "2026-07-11", "lab_id": 1,'
        ' "program": "surrogate"}'
    )
    mocks.events.get_for_contact.side_effect = [[], [_sent_event(_SENT_PAYLOAD)]]
    cb, collapse, logs = await _run_confirm(state, app_container)
    collapse.assert_not_awaited()  # no false "all done" card
    texts = [c.kwargs.get("text", "") for c in cb.bot.send_message.call_args_list]
    assert any("проверьте" in t for t in texts)  # honest banner, not failure
    assert any(
        e["event"] == "brain_dialog_outcome_mismatch" and e["log_level"] == "error"
        for e in logs
    )
    assert await state.get_state() is None  # dialog ended — no duplicating re-✅


async def test_missing_facts_on_dispatch_errors(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # A dispatch confirm WITHOUT its [[FACTS:]] line is a contract violation —
    # same honest-banner path (the send happened; never a false failure).
    await _seed_entry(state, AsyncMock())
    mocks.events.get_for_contact.side_effect = [[], [_sent_event(_SENT_PAYLOAD)]]
    _cb, collapse, logs = await _run_confirm(state, app_container)
    collapse.assert_not_awaited()
    assert any(e["event"] == "brain_dialog_outcome_mismatch" for e in logs)
    assert await state.get_state() is None


async def test_confirm_facts_match_collapses(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        confirm_facts='{"appointment_date": "2026-07-10", "lab_id": 1,'
        ' "program": "surrogate"}'
    )
    mocks.events.get_for_contact.side_effect = [[], [_sent_event(_SENT_PAYLOAD)]]
    _cb, collapse, logs = await _run_confirm(state, app_container)
    collapse.assert_awaited_once()
    assert not any(e["event"] == "brain_dialog_outcome_mismatch" for e in logs)


async def test_non_dispatch_confirm_skips_facts_check(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # A link/program-only ✅ (outcome ok, sent False) has no FACTS contract —
    # the collapse proceeds without a banner.
    await _seed_entry(state, AsyncMock())
    mocks.events.get_for_contact.side_effect = [
        [],
        [
            CandidateEvent(
                id=1,
                contact_id=101,
                event_type=EventType.CONTACT_LINK_SUSPECTED,
                payload={},
                created_at=datetime(2026, 7, 5, tzinfo=UTC),
                created_by=77,
            )
        ],
    ]
    _cb, collapse, logs = await _run_confirm(state, app_container)
    collapse.assert_awaited_once()
    assert not any(e["event"] == "brain_dialog_outcome_mismatch" for e in logs)


# ---- Task 13: the weekday seatbelt on the confirm --------------------------


async def test_weekday_seatbelt_refuses_mismatched_confirm(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    # FACTS puts the date on a Saturday, but the manager typed «в эту пятницу»:
    # the belt refuses the commit and hands the brain a SEATBELT directive to
    # re-resolve — confirm_turn never runs, the dialog stays open.
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        confirm_facts='{"appointment_date": "2026-07-18", "lab_id": 1,'
        ' "program": "surrogate"}',
        last_input_text="отправь её в эту пятницу",
    )
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    with (
        patch(f"{_MODULE}.confirm_turn", AsyncMock()) as confirm,
        patch(f"{_MODULE}.feed_input", AsyncMock()) as feed,
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    confirm.assert_not_awaited()
    feed.assert_awaited_once()
    assert feed.await_args is not None
    assert feed.await_args.kwargs["prompt"].startswith("SEATBELT: ")
    assert feed.await_args.kwargs["tool_context"].confirmed is False
    cb.bot.edit_message_reply_markup.assert_awaited_once()  # the dead ✅ is pulled
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    assert any(e["event"] == "facts_weekday_refused" for e in logs)


async def test_weekday_seatbelt_passes_matching_confirm(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    # 2026-07-17 IS a Friday — the named weekday matches → the normal confirm
    # runs, no seatbelt feed.
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        confirm_facts='{"appointment_date": "2026-07-17", "lab_id": 1,'
        ' "program": "surrogate"}',
        last_input_text="отправь её в эту пятницу",
    )
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    with (
        patch(f"{_MODULE}.confirm_turn", AsyncMock()) as confirm,
        patch(f"{_MODULE}.feed_input", AsyncMock()) as feed,
    ):
        async with app_container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    confirm.assert_awaited_once()
    feed.assert_not_awaited()


async def test_cancel_deletes_all_but_entry_and_rerenders_submenu(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    await state.update_data(dialog_msg_ids=[500, 600, 601])
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_cancel")
    cb = _cb(msg_id=601)
    with (
        patch(f"{_MODULE}.delete_messages_chunked", AsyncMock()) as deleter,
        patch(f"{_MODULE}.fire_and_forget_sub_track_b_menu_render") as rerender,
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            AsyncMock(return_value=_card()),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(cb, state=state, dishka_container=req)
    deleter.assert_awaited_once_with(cb.bot, 77, [600, 601])  # entry excluded
    rerender.assert_called_once()
    assert rerender.call_args.kwargs["msg_id"] == 500
    assert await state.get_state() is None
    assert any(e["event"] == "brain_dialog_cancelled" for e in logs)


async def test_submenu_empty_stage_enters_dialog() -> None:
    # EMPTY/CLOSED → the SAME dialog (owner-locked); the old program screen +
    # calendar entries are gone from the dispatch.
    import apps.potential.features.potential_pipeline.handlers.track_b.submenu_handler as sm  # noqa: E501

    src = Path(sm.__file__).read_text(encoding="utf-8")
    assert "enter_producer_dialog" in src
    assert "enter_program_choice" not in src
    assert "enter_analyses_picker" not in src


async def test_confirm_flashes_brain_toast_instantly(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # Owner 2026-07-04: the ✅ toast is the brain's pre-composed [[TOAST: …]],
    # answered the INSTANT the button is pressed (the answer window dies
    # during the model turn); the deferred middleware answer is disabled.
    await _seed_entry(state, AsyncMock())
    await state.update_data(confirm_toast="Отправляю в лабораторию…")
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    cb_answer = MagicMock()
    async with app_container() as req:
        with patch(f"{_MODULE}.confirm_turn", AsyncMock()):
            await handler(
                cb,
                state=state,
                callback_answer=cb_answer,
                trainee=_manager_row(),
                dishka_container=req,
            )
    cb.answer.assert_awaited_once_with(text="Отправляю в лабораторию…")
    cb_answer.disable.assert_called_once()
    # the pressed confirm's buttons vanish immediately (no dead [✅] hanging
    # through the model turn)
    strip = cb.bot.edit_message_reply_markup.await_args
    assert strip.kwargs["message_id"] == 610
    assert strip.kwargs["reply_markup"] is None


async def test_confirm_toast_falls_back_when_brain_skipped_it(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())  # no confirm_toast in FSM
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    async with app_container() as req:
        with patch(f"{_MODULE}.confirm_turn", AsyncMock()):
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    cb.answer.assert_awaited_once_with(text="⏳ Выполняю…")


# ---- Post-work review additions ----------------------------------------------


async def test_advisor_context_failure_degrades_not_dead_ends(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # History is an enhancement: a DB blip in the advisor context must log +
    # feed the turn with empty HISTORY, never kill the dialog.
    import asyncpg

    await _seed_entry(state, AsyncMock())
    mocks.advisor.build_advisor_context.side_effect = asyncpg.PostgresError("blip")
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with (
            patch(f"{_MODULE}.feed_input", AsyncMock()) as feed,
            structlog.testing.capture_logs() as logs,
        ):
            await handler(
                _msg(),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    feed.assert_awaited_once()
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    assert "HISTORY:\n\n" in prompt  # empty history block, turn still fed
    assert any(e["event"] == "producer_advisor_context_failed" for e in logs)


async def test_document_input_captures_with_document_mime(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # Passports arrive as PDF scans too — the msg.document branch mirrors the
    # photo one (mime fallback + [файл получен: document] + caption concat).
    await _seed_entry(state, AsyncMock())
    doc = MagicMock()
    doc.file_id = "pdf-file-1"
    doc.mime_type = "application/pdf"
    msg = _msg(text=None)
    msg.photo = None
    msg.document = doc
    msg.caption = "паспорт Азизы"
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                msg,
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    capture_kwargs = mocks.capture.capture.await_args.kwargs
    assert capture_kwargs["mime"] == "application/pdf"
    assert capture_kwargs["file_id"] == "pdf-file-1"
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    assert "[файл получен: document] паспорт Азизы" in prompt
    assert feed.await_args.kwargs["tool_context"].file_id == "pdf-file-1"


async def test_capture_failure_reply_updates_ledger_anchor(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # The error reply is a BOT message — it must go through the engine ledger
    # so last_bot_msg_id points at it (the collapse's edit-into-anchor target).
    await _seed_entry(state, AsyncMock())
    mocks.capture.capture.side_effect = RuntimeError("gcs down")
    msg = _msg(text=None, photo=[MagicMock(file_id="ph-1")])
    msg.bot.send_message.return_value.message_id = 700
    msg.bot.get_file = AsyncMock()
    msg.bot.download = AsyncMock()
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                msg,
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    feed.assert_not_awaited()  # the turn is NOT sent on capture failure
    data = await state.get_data()
    assert data["last_bot_msg_id"] == 700
    assert 700 in data["dialog_msg_ids"]


# ---- 1d Task 21 (D5b): the ACTIVE stage enters the dialog too -----------------


async def test_active_stage_enters_dialog(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # D5b: the transitional waiting sub-card (🟢 Сдала / 📅 / ❌) is DEAD —
    # an ACTIVE 🧪 tap opens the SAME brain dialog (reschedule/close/question
    # are conducted via the Task 11/12 tools).
    from apps.potential.features.potential_pipeline.handlers.track_b import (
        submenu_handler,
    )
    from apps.potential.models.analyses_state import AnalysesState
    from apps.potential.models.enums import TrackBStageKind

    card = _card()
    card.analyses = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=datetime(2026, 7, 10, tzinfo=UTC).date(),
        send_id=5,
    )
    card.phones = [MagicMock()]
    card.contact.city = "Ташкент"  # complete anketa — no validation popup
    mocks.session.get_ui_state.return_value = {"opened_contact_id": 101}
    router = submenu_handler.create_analyses_menu_router()
    handler = None
    for h in router.callback_query.handlers:
        if h.callback.__name__ == "on_analyses_stage":
            handler = h.callback
    assert handler is not None
    cb = _cb(msg_id=500)
    with (
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            AsyncMock(return_value=card),
        ),
        patch(
            "apps.potential.features.potential_pipeline.handlers.track_b."
            "producer_dialog.enter_producer_dialog",
            AsyncMock(),
        ) as enter,
    ):
        async with app_container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=MagicMock(),
                dishka_container=req,
            )
    enter.assert_awaited_once()


async def test_cancel_from_the_thinking_state_closes_the_action(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """F2-39 (BODY half; the registration half lives in
    `test_cancel_while_thinking.py`): a ◀ pressed while «мозг думает» runs the
    REAL cancel — the action closes and the manager is never told his live
    dialog expired. Before fix-5 this click reached no handler at all."""
    await _seed_entry(state, AsyncMock())
    await state.set_state(BrainDialogSG.normalizing)

    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_cancel")
    cb = _cb()
    cb.bot = AsyncMock()
    async with app_container() as req:
        await handler(cb, state=state, dishka_container=req)

    assert await state.get_state() is None

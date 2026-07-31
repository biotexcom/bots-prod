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

import asyncpg
import pytest
import structlog.testing
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
    create_producer_dialog_router,
    drain_pending_press_deliveries,
    enter_producer_dialog,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.providers.confirm_deps import ProducerConfirmDeps
from apps.potential.providers.intake_deps import ProducerIntakeDeps
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.lab_partners_reader import LabPartnersReader, LabRow
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.repositories.protocols import EventReader, ProgramTypeWriter
from apps.potential.repositories.redis_potential_session import (
    SCREEN_DIALOG,
    RedisPotentialSession,
)
from apps.potential.services.producer_state import ProducerStateSource
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
)
from libs.core.config import Settings
from libs.doctor_link import DoctorDispatcher
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG
from libs.models.contact import Contact
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.vision.prefetch import VisionPrefetchService

_MODULE = "apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog"


def _renderable_card() -> PotentialCardData:
    """A real card — the instant redraw builds text + keyboard from it."""
    return PotentialCardData(
        contact=Contact(
            id=101,
            name="Анна",
            created_at=datetime(2026, 4, 1, tzinfo=UTC),
            updated_at=datetime(2026, 4, 1, tzinfo=UTC),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


class _Mocks:
    def __init__(self, settings: Settings) -> None:
        self.process_manager = AsyncMock(spec=NormalizerProcessManager)
        # vision-speed §4.10: `session_store` is a PROPERTY, so spec'ing gives a
        # plain attribute — the pointer oracle awaits `get_pointer`, and the
        # default None means «no successful turn yet» = the full preamble.
        self.process_manager.session_store = MagicMock()
        self.process_manager.session_store.get_pointer = AsyncMock(return_value=None)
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
        # fix-2 ledger 5: the redraw runs BEFORE the work, so the fetcher
        # must answer with a card the renderer can actually build.
        self.fetcher.fetch_card.return_value = _renderable_card()
        self.session = AsyncMock(spec=RedisPotentialSession)
        # fix-6 T5c: the `doctors:` STATE line reads the registry through the
        # doctor_link port. Default: an UNSEEDED stand — no line at all.
        self.doctor_link = AsyncMock(spec=DoctorDispatcher)
        self.doctor_link.doctor_names.return_value = {}
        # vision-speed §4.6: `start` is SYNC (it spawns the task itself), so the
        # double must be a MagicMock — an AsyncMock would silently swallow it.
        self.prefetcher = MagicMock(spec=VisionPrefetchService)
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
    def confirm_deps(self) -> ProducerConfirmDeps:
        # fix-2 T19 / fix-3 §4.6: the ✅ handler's four services ride ONE key.
        return ProducerConfirmDeps(
            process_manager=self._m.process_manager,
            card_fetcher=self._m.fetcher,
            session=self._m.session,
            settings=self._m.settings,
        )

    @provide(scope=Scope.REQUEST)
    def doctor_link(self) -> DoctorDispatcher:
        return self._m.doctor_link

    @provide(scope=Scope.REQUEST)
    def intake_deps(self) -> ProducerIntakeDeps:
        # vision-speed T9: capture + the capture-time eye ride ONE key.
        return ProducerIntakeDeps(
            capture=self._m.capture, prefetcher=self._m.prefetcher
        )

    @provide(scope=Scope.REQUEST)
    def producer_state(self) -> ProducerStateSource:
        # The REAL coordinator over the mocked sources — the STATE blocks are
        # composed by shipped code, not stubbed.
        return ProducerStateSource(labs=self._m.labs, doctors=self._m.doctor_link)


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
    *,
    text: str | None = "сдаёт на суррогатство завтра",
    photo: Any = None,
    video: Any = None,
) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = 77
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.text = text
    msg.photo = photo
    msg.document = None
    msg.video = video
    msg.caption = None
    return msg


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _seed_entry(
    state: FSMContext, bot: AsyncMock, session: AsyncMock | None = None
) -> None:
    cb = _cb()
    cb.bot = bot
    await enter_producer_dialog(
        cb,
        state,
        101,
        card=_card(),
        bot=bot,
        manager=AsyncMock(spec=NormalizerProcessManager),
        # REQUIRED since Post-work: the optional default let production skip
        # the DIALOG screen-name write and the mirror painted over dialogs.
        session=session or AsyncMock(),
    )


async def test_entry_names_the_dialog_screen_for_the_mirror(
    state: FSMContext,
) -> None:
    """fix-3 Post-work (code-reviewer critical): entry MUST write SCREEN_DIALOG,
    or the instant mirror repaints a card over the live brain conversation."""
    session = AsyncMock()
    await _seed_entry(state, AsyncMock(), session=session)
    session.set_current_screen.assert_awaited_once_with(77, SCREEN_DIALOG)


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
    assert "Что делаем дальше?" in text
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
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    # vision-speed §4.10: a live pointer IS «this dialog already succeeded».
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value="sid-1")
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


async def test_staging_store_answers_what_this_turn_parked(
    state: FSMContext,
) -> None:
    # vision-speed §4.9: Seatbelt 2 asks the store what THIS compose turn has
    # already parked, so a link staged one tool-call earlier counts as the
    # passport it is about to be.
    from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
        FsmStagingStore,
    )

    store = FsmStagingStore(state)
    assert store.staged_args("link_by_passport") is None
    await store.append("link_by_passport", {"dob": "2000-01-02"})
    await store.append("send_to_lab", {"lab_id": 1})
    assert store.staged_args("link_by_passport") == {"dob": "2000-01-02"}
    assert store.staged_args("close_send") is None


async def test_staging_store_answers_the_latest_stage_of_the_turn(
    state: FSMContext,
) -> None:
    # A brain that re-stages the same tool corrected itself — the LAST args win.
    from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
        FsmStagingStore,
    )

    store = FsmStagingStore(state)
    await store.append("link_by_passport", {"dob": "1980-01-02"})
    await store.append("link_by_passport", {"dob": "2000-01-02"})
    assert store.staged_args("link_by_passport") == {"dob": "2000-01-02"}


async def test_on_confirm_toolcontext_confirmed(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    # №16a: the press IS the confirmed turn — every staged tool re-runs its
    # ladder with confirmed=True, and staging is over (a tool called here must
    # commit, never re-park).
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[{"tool": "link_by_passport", "args": {}}])
    seen: list[Any] = []

    async def _run(args: dict[str, Any], ctx: Any) -> dict[str, Any]:
        seen.append(ctx)
        return {"content": [{"type": "text", "text": "ok"}]}

    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", {"link_by_passport": _run}),
        patch(f"{_MODULE}.collapse_dialog", AsyncMock()),
    ):
        async with app_container() as req:
            await handler(
                _cb(msg_id=610),
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert seen[0].confirmed is True
    assert seen[0].staging is None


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


# ---- fix-3 §4.6: the ✅ press executes STAGED actions, in code ---------------

_STAGED_LINK = {"tool": "link_by_passport", "args": {"surname": "К"}}
_STAGED_SEND = {
    "tool": "send_to_lab",
    "args": {"lab_id": 1, "program": "surrogate", "appointment_date": "2026-07-10"},
}
_STAGED_ASK_LAB = {"tool": "ask_lab", "args": {"text_ru": "?", "text_uz": "?"}}


def _tool_result(text: str, *, is_error: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    if is_error:
        out["is_error"] = True
    return out


def _recording_runner(calls: list[str], name: str, reply: str = "ok") -> Any:
    async def _run(args: dict[str, Any], ctx: Any) -> dict[str, Any]:
        calls.append(name)
        return _tool_result(reply)

    return _run


def _runners(calls: list[str], **replies: str) -> dict[str, Any]:
    """A PRODUCER_TOOL_RUNNERS stand-in recording call ORDER (the code-pinned
    precedence is the unit under test), each tool answering `replies[tool]`."""
    return {
        tool: _recording_runner(calls, tool, replies.get(tool, "ok"))
        for tool in ("link_by_passport", "send_to_lab", "ask_lab", "close_send")
    }


async def _press(
    state: FSMContext,
    app_container: AsyncContainer,
    *,
    runners: dict[str, Any] | None = None,
    cb: MagicMock | None = None,
    callback_answer: MagicMock | None = None,
) -> tuple[MagicMock, AsyncMock, list[MutableMapping[str, Any]]]:
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = cb or _cb(msg_id=610)
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", runners or {}, clear=False),
        patch(f"{_MODULE}.collapse_dialog", AsyncMock()) as collapse,
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=callback_answer or MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    return cb, collapse, logs


async def test_press_executes_staged_sync_actions_with_no_model_turn(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    """The whole point of §4.6: ✅ commits without the model. The process
    manager is a mock that must never be touched — and the CODE-pinned
    precedence runs the passport before the send even though the brain staged
    them the other way round (grill §5.10)."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_SEND, _STAGED_LINK])
    calls: list[str] = []

    _, collapse, logs = await _press(state, app_container, runners=_runners(calls))

    assert calls == ["link_by_passport", "send_to_lab"]
    mocks.process_manager.send.assert_not_called()
    collapse.assert_awaited_once()
    assert await state.get_state() is None
    assert any(e["event"] == "producer_press_completed" for e in logs)


async def test_press_survives_a_crashing_tool_and_still_cleans_up(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """Post-work (silent-failure finding 1): a RAISING tool gets the same
    graceful stop as a refusing one — later actions dropped, the crash paged,
    and the tail (redraw · clear · leave) still runs so she is never stranded
    in a dialog whose keyboard the press already stripped."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_LINK, _STAGED_SEND])
    calls: list[str] = []
    runners = _runners(calls)

    async def _boom(args: dict[str, Any], ctx: Any) -> dict[str, Any]:
        calls.append("link_by_passport")
        raise RuntimeError("db down")

    runners["link_by_passport"] = _boom

    _, collapse, logs = await _press(state, app_container, runners=runners)

    assert calls == ["link_by_passport"]  # the later action was dropped
    collapse.assert_awaited_once()  # the card still redrew
    assert await state.get_state() is None  # FSM never stranded
    assert any(
        e["event"] == "producer_press_tool_crashed" and e["tool"] == "link_by_passport"
        for e in logs
    )


async def test_an_unknown_staged_tool_is_dropped_and_the_rest_still_runs(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """Post-work (test-analyzer gap 2): a stale/hallucinated tool name in the
    staged blob — a retired tool surviving a deploy, a brain typo — must be
    dropped LOUDLY by `_staged_actions`, never reach the runner lookup as a
    KeyError, and must not take the legitimate actions down with it."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        staged_actions=[{"tool": "retired_tool", "args": {}}, _STAGED_LINK]
    )
    calls: list[str] = []

    _, collapse, logs = await _press(state, app_container, runners=_runners(calls))

    assert calls == ["link_by_passport"]  # the real action still ran
    assert any(
        e["event"] == "producer_press_unknown_tool" and e["tool"] == "retired_tool"
        for e in logs
    )
    collapse.assert_awaited_once()
    assert await state.get_state() is None


async def test_press_with_nothing_staged_pages_the_owner_and_says_nothing(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """A confirm shown with nothing staged is a BRAIN defect (owner
    2026-07-30): only the owner can repair it, so it pages the error topic at
    ERROR and the manager gets no text — her fresh card is the whole truth."""
    await _seed_entry(state, AsyncMock())  # no staged_actions
    cb = _cb(msg_id=610)
    cb_answer = MagicMock()

    _, collapse, logs = await _press(
        state, app_container, cb=cb, callback_answer=cb_answer
    )

    cb.answer.assert_not_awaited()  # no text on the button
    cb.bot.send_message.assert_not_awaited()  # and none in the chat
    collapse.assert_awaited_once()
    assert await state.get_state() is None
    assert any(
        e["event"] == "producer_press_nothing_staged" and e["log_level"] == "error"
        for e in logs
    )


async def test_press_refusal_stops_the_rest_and_pages_the_owner(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """State drifted between the confirm and the press: the refusal pages the
    error topic with the tool and its exact words, the later actions are
    dropped (whatever committed above STANDS — grill §5.1), and the fresh card
    is her only signal — she cannot fix a race, the owner can (owner
    2026-07-30)."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_LINK, _STAGED_SEND])
    calls: list[str] = []
    runners = _runners(calls, send_to_lab="refused: analyses stage already active")

    cb, collapse, logs = await _press(state, app_container, runners=runners)

    assert calls == ["link_by_passport", "send_to_lab"]
    assert any(
        e["event"] == "producer_press_refused" and e["log_level"] == "error"
        for e in logs
    )
    collapse.assert_awaited_once()
    cb.bot.send_message.assert_not_awaited()  # nothing said to the manager


async def test_a_refusal_drops_the_later_staged_actions(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_LINK, _STAGED_SEND])
    calls: list[str] = []
    runners = _runners(calls, link_by_passport="refused: dob missing")

    await _press(state, app_container, runners=runners)

    assert calls == ["link_by_passport"]  # the send never ran


async def test_delivery_class_runs_in_the_background_after_the_redraw(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """A delivery IS a group post on the 20/min budget — the press must not
    wait for it, and the card must already be redrawn when it starts."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_SEND, _STAGED_ASK_LAB])
    calls: list[str] = []
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    # The drain runs INSIDE the patch: the background task outlives the press,
    # and a restored runner map would let it hit the real tool.
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", _runners(calls)),
        patch(f"{_MODULE}.collapse_dialog", AsyncMock()) as collapse,
    ):
        async with app_container() as req:
            await handler(
                _cb(msg_id=610),
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
            assert calls == ["send_to_lab"]  # the ask has NOT run yet
            collapse.assert_awaited_once()  # ...and the card is already drawn
            await drain_pending_press_deliveries()
    assert calls == ["send_to_lab", "ask_lab"]


async def test_a_second_press_finds_nothing_staged(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    """Double-press safety: the first press clears the FSM, so the second one
    takes the «session stale» arm instead of committing twice."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_LINK])
    calls: list[str] = []

    await _press(state, app_container, runners=_runners(calls))
    await _press(state, app_container, runners=_runners(calls))

    assert calls == ["link_by_passport"]


# ---- Task 13: the weekday seatbelt on the confirm --------------------------


async def test_weekday_seatbelt_refuses_mismatched_confirm(
    state: FSMContext, app_container: AsyncContainer
) -> None:
    # The STAGED date is a Saturday, but the manager typed «в эту пятницу»: the
    # belt refuses the commit and hands the brain a SEATBELT directive to
    # re-resolve — nothing is executed, the dialog stays open. fix-3 §4.6: the
    # belt reads what will be COMMITTED (the staged args), not [[FACTS:]].
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        staged_actions=[
            {
                "tool": "send_to_lab",
                "args": {
                    "lab_id": 1,
                    "program": "surrogate",
                    "appointment_date": "2026-07-18",
                },
            }
        ],
        last_input_text="отправь её в эту пятницу",
    )
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    calls: list[str] = []
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", _runners(calls)),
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
    assert calls == []  # nothing committed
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
    # 2026-07-17 IS a Friday — the named weekday matches → the staged action
    # commits, no seatbelt feed.
    await _seed_entry(state, AsyncMock())
    await state.update_data(
        staged_actions=[
            {
                "tool": "send_to_lab",
                "args": {
                    "lab_id": 1,
                    "program": "surrogate",
                    "appointment_date": "2026-07-17",
                },
            }
        ],
        last_input_text="отправь её в эту пятницу",
    )
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    cb = _cb(msg_id=610)
    calls: list[str] = []
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", _runners(calls)),
        patch(f"{_MODULE}.collapse_dialog", AsyncMock()),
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
    assert calls == ["send_to_lab"]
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


async def test_cancel_with_the_card_gone_skips_the_rerender_and_says_so(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    """Post-work (test-analyzer gap 3): the girl vanished (trash/transfer)
    while the dialog was open — cancel must NOT try to render a submenu for a
    card that no longer exists, and the log must carry card_gone=True."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(dialog_msg_ids=[500, 600])
    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_cancel")
    cb = _cb(msg_id=600)
    with (
        patch(f"{_MODULE}.delete_messages_chunked", AsyncMock()),
        patch(f"{_MODULE}.fire_and_forget_sub_track_b_menu_render") as rerender,
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            AsyncMock(return_value=None),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(cb, state=state, dishka_container=req)
    rerender.assert_not_called()
    assert await state.get_state() is None
    assert any(
        e["event"] == "brain_dialog_cancelled" and e.get("card_gone") is True
        for e in logs
    )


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
    await state.update_data(
        confirm_toast="Отправляю в лабораторию…", staged_actions=[_STAGED_LINK]
    )
    cb = _cb(msg_id=610)
    cb_answer = MagicMock()
    calls: list[str] = []
    await _press(
        state,
        app_container,
        runners=_runners(calls),
        cb=cb,
        callback_answer=cb_answer,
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
    await state.update_data(staged_actions=[_STAGED_LINK])
    cb = _cb(msg_id=610)
    calls: list[str] = []
    await _press(state, app_container, runners=_runners(calls), cb=cb)
    cb.answer.assert_awaited_once_with(text="⏳ Выполняю…")


# ---- Post-work review additions ----------------------------------------------


async def test_advisor_context_failure_degrades_not_dead_ends(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # History is an enhancement: a DB blip in the advisor context must log +
    # feed the turn with empty HISTORY, never kill the dialog.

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


async def test_a_failing_redraw_never_costs_the_commit(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    """D5: the redraw is her «done» signal, not the commit. If it breaks, the
    staged actions have ALREADY committed — and the failure PAGES."""
    await _seed_entry(state, AsyncMock())
    await state.update_data(staged_actions=[_STAGED_LINK])
    calls: list[str] = []

    async def _boom(*a: Any, **k: Any) -> None:
        raise TelegramNetworkError(method=MagicMock(), message="down")

    router = create_producer_dialog_router()
    handler = _handler(router.callback_query, "on_confirm")
    with (
        patch.dict(f"{_MODULE}.PRODUCER_TOOL_RUNNERS", _runners(calls)),
        patch(f"{_MODULE}.collapse_dialog", _boom),
        structlog.testing.capture_logs() as logs,
    ):
        async with app_container() as req:
            await handler(
                _cb(msg_id=610),
                state=state,
                callback_answer=MagicMock(),
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert calls == ["link_by_passport"]
    assert any(
        e["event"] == "confirm_instant_redraw_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_a_video_is_captured_and_fed_like_any_other_file(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # vision-speed §4.7: Gemini reads a gs:// clip natively (audio included), so
    # the dialog no longer has to refuse one.
    await _seed_entry(state, AsyncMock())
    video = MagicMock()
    video.file_id = "tg-video-3"
    video.mime_type = "video/mp4"
    msg = _msg(text=None, video=video)
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                msg, state=state, trainee=_manager_row(), dishka_container=req
            )
    assert mocks.capture.capture.await_args.kwargs["mime"] == "video/mp4"
    assert mocks.capture.capture.await_args.kwargs["file_id"] == "tg-video-3"
    assert feed.await_args is not None
    assert "[файл получен: video]" in feed.await_args.kwargs["prompt"]
    data = await state.get_data()
    assert data["last_file_kind"] == "video"


async def test_a_video_without_a_declared_mime_still_captures_as_mp4(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # Telegram may omit mime_type; a None there must not reach the eye as the
    # literal string "None" nor fall through to the document branch.
    await _seed_entry(state, AsyncMock())
    video = MagicMock()
    video.file_id = "tg-video-4"
    video.mime_type = None
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()):
            await handler(
                _msg(text=None, video=video),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert mocks.capture.capture.await_args.kwargs["mime"] == "video/mp4"


async def test_the_prefetch_starts_after_capture_and_before_the_brain(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # vision-speed §4.6: the whole latency win is this ORDER. Capture first (the
    # eye needs a files row + gs:// URI), then the read, then the brain turn —
    # so the read runs in parallel with the brain's first thought.
    await _seed_entry(state, AsyncMock())
    order: list[str] = []
    mocks.capture.capture.side_effect = lambda **kw: order.append("capture")
    mocks.prefetcher.start.side_effect = lambda **kw: order.append("prefetch")
    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")

    async def _feed(*a: Any, **kw: Any) -> None:
        order.append("feed")

    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock(side_effect=_feed)):
            await handler(
                _msg(text=None, photo=[photo_size]),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    assert order == ["capture", "prefetch", "feed"]
    assert mocks.prefetcher.start.call_args.kwargs["mime"] == "image/jpeg"
    assert mocks.prefetcher.start.call_args.kwargs["file_id"] == "tg-photo-9"


async def test_a_failed_capture_starts_no_prefetch(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # A file with no files row / gs:// URI is unreadable — a speculative read
    # would only burn a Gemini call to answer `unreadable`.
    await _seed_entry(state, AsyncMock())
    mocks.capture.capture.side_effect = RuntimeError("gcs down")
    photo_size = MagicMock()
    photo_size.file_id = "tg-photo-9"
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        await handler(
            _msg(text=None, photo=[photo_size]),
            state=state,
            trainee=_manager_row(),
            dishka_container=req,
        )
    mocks.prefetcher.start.assert_not_called()


async def test_a_text_turn_starts_no_prefetch(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # There is no file to read — the registry must not gain a phantom entry.
    await _seed_entry(state, AsyncMock())
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()):
            await handler(
                _msg(text="привет"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
    mocks.prefetcher.start.assert_not_called()


# ---- vision-speed T12: the session pointer decides the preamble -------------


async def test_a_failed_first_turn_still_gets_the_full_preamble_next_message(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    # The second live confabulation (2026-07-31): the first turn errored, the
    # write-ahead flag was ALREADY True, and the manager's next message went out
    # as a bare INPUT — so the brain answered «списка не вижу» about labs it had
    # never been shown.
    await _seed_entry(state, AsyncMock())
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value=None)
    router = create_producer_dialog_router()
    handler = _handler(router.message, "on_dialog_input")
    async with app_container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(
                _msg(text="привет"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
            assert feed.await_args is not None
            first = feed.await_args.kwargs["prompt"]
            # the turn FAILED — no pointer was written
            await handler(
                _msg(text="а список лабораторий?"),
                state=state,
                trainee=_manager_row(),
                dishka_container=req,
            )
            assert feed.await_args is not None
            second = feed.await_args.kwargs["prompt"]
    for block in ("ROLE:", "HISTORY:", "LABS:"):
        assert block in first, block
        assert block in second, block


async def test_a_successful_turn_makes_the_next_message_bare(
    state: FSMContext, app_container: AsyncContainer, mocks: _Mocks
) -> None:
    await _seed_entry(state, AsyncMock())
    mocks.process_manager.session_store.get_pointer = AsyncMock(return_value="sid-1")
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
    assert feed.await_args.kwargs["prompt"] == "INPUT: лучше в четверг"


def test_the_producer_no_longer_writes_a_first_turn_flag() -> None:
    # A write-ahead flag cannot know whether the turn it precedes succeeded;
    # the pointer can, because `set_pointer` fires only on success.
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py"
    ).read_text(encoding="utf-8")
    assert "first_turn_done" not in src

"""T12 — `ask_lab`: the manager's FORMAL question to the lab.

The doctor got a formal question in f9; the lab had only `deliver`, a fire-and-
forget message with no state. This tool mirrors `ask_doctor` one rung down: it
posts through the SHIPPED lab deliver seam and writes the `question` payload the
one fold reads, so the card grows a 🧪 question line and the lab's reply closes
it.

Two things it deliberately does NOT copy from `ask_doctor`:

* the age/program gates — they are about the DOCTOR's admission decision and
  say nothing about a tube;
* a girl-less ask still works (`general=true`) — it rides the lab's General
  topic and, per the shipped C26 rule, writes no event at all.

The one-open-question belt becomes PER-PERFORMER here: an open doctor question
must not block a lab one, which is the whole point of T10's per-performer fold.
"""

from __future__ import annotations

import importlib
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from dishka import AnyOf, AsyncContainer, Provider, Scope, make_async_container, provide

from apps.potential.mcp_producer_messages import ProducerMsg
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.protocols import EventReader, EventWriter
from apps.potential.services.protocols import CardFetcher
from libs.lab_link import LabChannelClosedError, LabDispatcher
from libs.llm.mcp.registry import ToolContext, all_tools, clear_registry
from libs.models.enums import Surface
from libs.repositories.protocols import ManagerAuthChecker


class _Mocks:
    def __init__(self) -> None:
        self.fetcher = AsyncMock()
        self.events = AsyncMock()
        self.lab_dispatcher = AsyncMock()
        self.lab_dispatcher.deliver.return_value = 4242
        self.managers = AsyncMock()


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher

    @provide(scope=Scope.REQUEST)
    def events(self) -> AnyOf[EventWriter, EventReader]:
        # fix-2 C20: the reply-is-read pass reads her events back.
        return self._m.events

    @provide(scope=Scope.REQUEST)
    def lab_dispatcher(self) -> LabDispatcher:
        return self._m.lab_dispatcher

    @provide(scope=Scope.REQUEST)
    def managers(self) -> ManagerAuthChecker:
        return self._m.managers


def _sent_to_lab(eid: int = 5) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.SENT_TO_LAB,
        payload={
            "lab_id": 7,
            "send_id": eid,
            "appointment_date": "2026-07-30",
        },
        created_at=datetime(2026, 7, 22, tzinfo=UTC),
        created_by=777,
    )


def _lab_question_event(eid: int = 10) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "manager",
            "section": "analyses",
            "text_ru": "какой пробирки не хватает?",
            "question": {"kind": "other", "performer": "lab"},
        },
        created_at=datetime(2026, 7, 24, tzinfo=UTC),
        created_by=777,
    )


def _doctor_question_event(eid: int = 11) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "manager",
            "text_ru": "можно ли её?",
            "question": {"kind": "pre_entry", "program": "surrogate"},
        },
        created_at=datetime(2026, 7, 24, tzinfo=UTC),
        created_by=777,
    )


def _card(events: list[CandidateEvent] | None = None) -> Any:
    card = MagicMock()
    card.analyses.kind = TrackBStageKind.ACTIVE
    card.contact.name = "Азиза"
    card.events = events if events is not None else [_sent_to_lab()]
    return card


@pytest.fixture
def mocks() -> _Mocks:
    m = _Mocks()
    m.fetcher.fetch_card.return_value = _card()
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


class _Staging:
    """A list-backed `StagingStore` — fix-3 §4.6's compose-turn parking spot."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    async def append(self, tool: str, args: dict[str, Any]) -> None:
        self.items.append({"tool": tool, "args": args})


def _ctx(
    container: AsyncContainer,
    *,
    confirmed: bool = True,
    contact_id: int | None = 101,
    staging: _Staging | None = None,
) -> ToolContext:
    return ToolContext(
        telegram_id=777,
        bot=AsyncMock(),
        surface=Surface.MANAGER_ANALYSES,
        container=container,
        contact_id=contact_id,
        confirmed=confirmed,
        staging=staging,
    )


def _args(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "text_ru": "какой пробирки не хватает?",
        "text_uz": "qaysi probirka yetishmayapti?",
    }
    base.update(over)
    return base


def _text_of(result: Any) -> str:
    return str(result["content"][0]["text"])


async def test_ask_lab_is_registered_on_the_manager_surface(
    tools: dict[str, Any],
) -> None:
    assert "ask_lab" in tools


async def test_it_posts_through_the_shipped_lab_seam_and_writes_the_question(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["ask_lab"].run(_args(), _ctx(container))

    kwargs = mocks.lab_dispatcher.deliver.await_args.kwargs
    assert kwargs["lab_id"] == 7
    assert "qaysi probirka" in kwargs["text_uz"]

    payload = mocks.events.append.await_args.kwargs["payload"]
    assert mocks.events.append.await_args.kwargs["event_type"] is EventType.LAB_MESSAGE
    assert payload["direction"] == "manager"
    assert payload["section"] == "analyses"
    assert payload["question"] == {"kind": "other", "performer": "lab"}
    assert payload["topic_message_id"] == 4242
    assert "4242" in _text_of(result)
    assert not result.get("is_error")


async def test_a_second_lab_ask_is_refused_while_one_is_open(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.fetcher.fetch_card.return_value = _card(
        [_sent_to_lab(), _lab_question_event()]
    )

    result = await tools["ask_lab"].run(_args(), _ctx(container))

    assert ProducerMsg.LAB_QUESTION_ALREADY_OPEN in _text_of(result)
    mocks.lab_dispatcher.deliver.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_an_open_DOCTOR_question_does_not_block_a_lab_ask(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """The belt is PER-PERFORMER (T10's fold). Two different people are being
    waited on; blocking one on the other is the bug T10 set out to kill."""
    mocks.fetcher.fetch_card.return_value = _card(
        [_sent_to_lab(), _doctor_question_event()]
    )

    result = await tools["ask_lab"].run(_args(), _ctx(container))

    assert not result.get("is_error")
    mocks.lab_dispatcher.deliver.assert_awaited_once()


async def test_an_open_LAB_question_does_not_block_a_doctor_ask(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """The mirror of the rule above, read from `ask_doctor`'s own belt — before
    T12 that belt asked the SHIPPED single-question view, which returns the
    latest ask overall, so a lab question would have refused a doctor one."""
    from apps.potential.services.track_state.question_state import (
        QuestionPerformer,
        QuestionStateKind,
        compute_question_state,
    )

    state = compute_question_state([_sent_to_lab(), _lab_question_event()])
    assert state.kind is QuestionStateKind.OPEN  # the single-question view
    assert (
        state.for_performer(QuestionPerformer.DOCTOR_1ST).kind is QuestionStateKind.NONE
    )


async def test_a_girl_less_ask_is_refused_now_that_general_is_board_only(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """fix-3 §4.19 (owner): every lab question rides a GIRL's topic, and her
    topic is born with her dispatch — so a question about nobody has nowhere to
    land. The General thread carries board cards only."""
    result = await tools["ask_lab"].run(_args(), _ctx(container, contact_id=None))

    mocks.lab_dispatcher.deliver.assert_not_awaited()
    mocks.events.append.assert_not_awaited()
    assert result.get("is_error")


async def test_it_is_confirm_gated_like_every_other_write(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    result = await tools["ask_lab"].run(_args(), _ctx(container, confirmed=False))

    assert result.get("is_error")
    mocks.lab_dispatcher.deliver.assert_not_awaited()


async def test_unconfirmed_ask_lab_stages_after_its_belt(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """fix-3 §4.6: the per-performer belt and the target resolve run on the
    COMPOSE turn; the lab hears nothing until the ✅ press."""
    staging = _Staging()

    out = await tools["ask_lab"].run(
        _args(), _ctx(container, confirmed=False, staging=staging)
    )

    assert "staged" in out["content"][0]["text"]
    assert staging.items == [{"tool": "ask_lab", "args": _args()}]
    mocks.lab_dispatcher.deliver.assert_not_awaited()
    mocks.events.append.assert_not_awaited()


async def test_a_closed_lab_channel_refuses_and_writes_no_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    """lab-one §4.4: her round closed and the sweep took the topic. The lab
    side raises before it would rebuild, so the tool refuses cleanly and the
    girl's history gains nothing."""
    mocks.lab_dispatcher.deliver.side_effect = LabChannelClosedError("gone")

    result = await tools["ask_lab"].run(_args(), _ctx(container))

    assert ProducerMsg.LAB_CHANNEL_CLOSED in _text_of(result)
    mocks.events.append.assert_not_awaited()

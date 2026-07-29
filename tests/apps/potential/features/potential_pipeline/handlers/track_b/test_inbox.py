"""f7 §4.9-4/5: the inbox item buttons — mark-read writes the per-item seen
event (watermark when the item is the OLDEST unread, Clarify 1) and deletes the
item message; reply hides every item message and seeds the producer dialog."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dishka import Provider, Scope, make_async_container, provide

from apps.potential.features.potential_pipeline.handlers.track_b.inbox import (
    InboxCb,
    create_inbox_router,
)
from apps.potential.features.potential_pipeline.render.inbox_items import (
    build_inbox_items,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.protocols import EventWriter
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import CardFetcher

pytestmark = [pytest.mark.asyncio]

_MODULE = "apps.potential.features.potential_pipeline.handlers.track_b.inbox"


def _dm(ev_id: int, gk: int, *, text: str = "Вопрос?") -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "doctor",
            "section": "doctor",
            "text_ru": text,
            "sender_name": "Иванова Наталья",
            "group_key": gk,
            "topic_message_id": 500 + ev_id,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )


def _lab_message(
    *, text_ru: str, sender_name: str = "Айнура", ev_id: int = 1
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "lab",
            "section": "analyses",
            "text_ru": text_ru,
            "sender_name": sender_name,
            "group_key": ev_id,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )


class _Mocks:
    def __init__(self, events: list[CandidateEvent]) -> None:
        self.session = AsyncMock(spec=RedisPotentialSession)
        self.session.get_ui_state.return_value = {"opened_contact_id": 101}
        self.fetcher = AsyncMock()
        card = MagicMock()
        card.events = events
        self.fetcher.fetch_card.return_value = card
        self.card = card
        self.events = AsyncMock()
        self.manager = AsyncMock(spec=NormalizerProcessManager)


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def session(self) -> RedisPotentialSession:
        return self._m.session

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher

    @provide(scope=Scope.REQUEST)
    def events(self) -> EventWriter:
        return self._m.events

    @provide(scope=Scope.APP)
    def manager(self) -> NormalizerProcessManager:
        return self._m.manager


def _handler(name: str) -> Any:
    router = create_inbox_router()
    for h in router.callback_query.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


def _cb() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 777
    cb.message.chat.id = 777
    cb.message.message_id = 900
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


@pytest.mark.parametrize(
    ("gk", "expected_key"),
    [
        (10, "up_to_event_id"),  # the OLDEST unread → the classic watermark
        (11, "seen_event_ids"),  # a newer item → per-item ids (Clarify 1)
    ],
)
async def test_read_button_deletes_item_and_writes_item_seen(
    gk: int, expected_key: str
) -> None:
    m = _Mocks([_dm(10, 10), _dm(11, 11)])
    container = make_async_container(_Deps(m))
    handler = _handler("on_inbox_read")
    cb = _cb()
    async with container() as req:
        await handler(
            cb,
            callback_data=InboxCb(act="k", gk=gk, sec="d"),
            dishka_container=req,
        )
    payload = m.events.append.await_args.kwargs["payload"]
    assert payload["section"] == "doctor"
    assert expected_key in payload
    cb.bot.delete_message.assert_awaited_once_with(chat_id=777, message_id=900)
    await container.close()


async def test_reply_button_hides_items_and_seeds_dialog() -> None:
    m = _Mocks([_dm(10, 10), _dm(11, 11)])
    container = make_async_container(_Deps(m))
    handler = _handler("on_inbox_reply")
    cb = _cb()
    state = AsyncMock()
    state.get_data.return_value = {"inbox_item_msg_ids": [900, 901]}
    entered = AsyncMock()
    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b."
        "producer_dialog.enter_producer_dialog",
        entered,
    ):
        async with container() as req:
            await handler(
                cb,
                callback_data=InboxCb(act="r", gk=10, sec="d"),
                state=state,
                dishka_container=req,
            )
        assert entered.await_args is not None
        kw = entered.await_args.kwargs
    # every item message hidden (the pressed one + the sibling)
    deleted = {c.kwargs["message_id"] for c in cb.bot.delete_message.await_args_list}
    assert deleted == {900, 901}
    # the seed: the answered item's doctor-topic message id + its group key
    assert kw["reply_to_message_id"] == 510
    assert kw["answering_group_key"] == 10
    assert "Вопрос?" in kw["seed_question"]
    await container.close()


def test_inbox_items_cluster_by_group_key_and_quote_answers() -> None:
    question = CandidateEvent(
        id=5,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "manager",
            "section": "doctor",
            "text_ru": "Когда роды?",
            "topic_message_id": 400,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )
    answer = CandidateEvent(
        id=6,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "doctor",
            "section": "doctor",
            "text_ru": "В марте 2025",
            "sender_name": "Иванова Наталья",
            "group_key": 6,
            "answers_topic_message_id": 400,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )
    items = build_inbox_items([question, answer], section="doctor")
    assert len(items) == 1
    assert "« Когда роды? »" in items[0].text
    assert "<b>Иванова Наталья</b>:" in items[0].text


def test_badge_sites_render_counts() -> None:
    """f7 §4.9-1: the list-row 💬 badge shows lab + doctor combined."""
    from apps.potential.features.potential_pipeline.render.list_view import (
        _with_unseen_badge,
    )

    assert _with_unseen_badge("Girl", 0) == "Girl"
    # fix-2 ledger 8: ALWAYS numbered — the bare-💬 case for one is retired.
    assert _with_unseen_badge("Girl", 1) == "Girl 💬1"
    assert _with_unseen_badge("Girl", 3) == "Girl 💬3"  # 2 lab + 1 doctor


async def test_read_button_on_gone_item_is_a_graceful_noop() -> None:
    # Post-work CR gap 6: a `gk` that no longer appears among the card's inbox
    # items (already handled on another device / concurrent press) writes NO
    # seen event but still removes the stale item message — never a crash.
    m = _Mocks([_dm(10, 10)])
    container = make_async_container(_Deps(m))
    handler = _handler("on_inbox_read")
    cb = _cb()
    async with container() as req:
        await handler(
            cb,
            callback_data=InboxCb(act="k", gk=99, sec="d"),  # not present
            dishka_container=req,
        )
    m.events.append.assert_not_awaited()
    cb.bot.delete_message.assert_awaited_once_with(chat_id=777, message_id=900)
    await container.close()


def test_inbox_item_converts_brain_markdown() -> None:
    """fix-2 ledger 10, second site: the item text went to Telegram raw under
    the global HTML parse mode — «**bold**» stayed literal."""
    ev = _lab_message(text_ru="Yaxshi, **topshiradi**.", sender_name="Айнура")
    [item] = build_inbox_items([ev], section="analyses")
    assert "<b>topshiradi</b>" in item.text
    assert "**" not in item.text


def test_inbox_item_escapes_html_in_the_message_and_the_name() -> None:
    """Worse than cosmetic: an unescaped `<` raised «can't parse entities»
    and the unread item never posted at all."""
    ev = _lab_message(text_ru="value < 5 & rising", sender_name="A<b>B")
    [item] = build_inbox_items([ev], section="analyses")
    assert "value &lt; 5 &amp; rising" in item.text
    assert "A&lt;b&gt;B" in item.text


def test_inbox_item_quoted_question_is_html_too() -> None:
    """BOTH halves are HTML — the quoted question rides the same boundary."""
    question = CandidateEvent(
        id=1,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "manager",
            "section": "doctor",
            "text_ru": "a < b?",
            "topic_message_id": 400,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )
    answer = CandidateEvent(
        id=2,
        contact_id=101,
        event_type=EventType.DOCTOR_MESSAGE,
        payload={
            "direction": "doctor",
            "section": "doctor",
            "text_ru": "**ha**",
            "sender_name": "Иванова Наталья",
            "group_key": 2,
            "answers_topic_message_id": 400,
        },
        created_at=datetime(2026, 7, 16, tzinfo=UTC),
        created_by=1,
    )
    [item] = build_inbox_items([question, answer], section="doctor")
    assert "a &lt; b?" in item.text
    assert "<b>ha</b>" in item.text

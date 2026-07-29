"""fix-2 §4.5 — the thread lives: one copy on screen, read kills it, bursts
debounce."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.handlers.track_b import thread
from apps.potential.features.potential_pipeline.handlers.track_b.thread import (
    conversation_key,
    drain_thread_reposts,
    post_thread_fresh,
    schedule_thread_repost,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.track_state.conversation_state import (
    ConversationPerformer,
)
from libs.core.i18n import _lang_var
from libs.files.link_tokens import LinkTokenService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_TID = 8600100901
_CID = 101
_DOMAIN = "example.test"


@pytest.fixture(autouse=True)
def _ru() -> None:
    _lang_var.set("ru")


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


def _lab_event(ev_id: int, *, text: str = "готово", **extra: Any) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=_CID,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "lab",
            "section": "analyses",
            "text_ru": text,
            "sender_name": "Айнура",
            **extra,
        },
        created_at=datetime(2026, 7, 29, tzinfo=UTC),
        created_by=1,
    )


def _card(events: list[CandidateEvent]) -> Any:
    return SimpleNamespace(contact=SimpleNamespace(id=_CID), events=events)


def _bot(next_id: int = 900) -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=next_id)
    return bot


async def test_opening_the_card_draws_exactly_one_copy(redis: FakeRedis) -> None:
    """Ledger 9's cure: open → back → open collects ONE message, not four."""
    session = RedisPotentialSession(redis)
    links = LinkTokenService(redis)
    bot = _bot(901)
    card = _card([_lab_event(1)])
    first = await post_thread_fresh(
        bot,
        session,
        links,
        telegram_id=_TID,
        contact_id=card.contact.id,
        events=card.events,
        performer=ConversationPerformer.LAB,
        domain=_DOMAIN,
    )
    bot.send_message.return_value = SimpleNamespace(message_id=902)
    second = await post_thread_fresh(
        bot,
        session,
        links,
        telegram_id=_TID,
        contact_id=card.contact.id,
        events=card.events,
        performer=ConversationPerformer.LAB,
        domain=_DOMAIN,
    )
    assert (first, second) == (901, 902)
    # the FIRST copy was deleted before the second was sent
    bot.delete_message.assert_awaited_once()
    assert bot.delete_message.await_args.kwargs["message_id"] == 901
    assert (
        await session.get_thread_msg_id(_TID, _CID, "lab") == 902
    )  # only the live one is anchored


async def test_the_posted_thread_joins_the_start_cleanup_list(
    redis: FakeRedis,
) -> None:
    """Ledger 9's other half: Назад must not leave it behind."""
    session = RedisPotentialSession(redis)
    await post_thread_fresh(
        _bot(910),
        session,
        LinkTokenService(redis),
        telegram_id=_TID,
        contact_id=_CID,
        events=[_lab_event(1)],
        performer=ConversationPerformer.LAB,
        domain=_DOMAIN,
    )
    cleanup: list[str] = await redis.lrange(  # type: ignore[misc]
        f"call:session:{_TID}:cleanup", 0, -1
    )
    assert "910" in cleanup


async def test_an_empty_round_posts_nothing_and_clears_a_stale_copy(
    redis: FakeRedis,
) -> None:
    session = RedisPotentialSession(redis)
    await session.save_thread_msg_id(_TID, _CID, "lab", 800)
    bot = _bot()
    posted = await post_thread_fresh(
        bot,
        session,
        LinkTokenService(redis),
        telegram_id=_TID,
        contact_id=_CID,
        events=[],
        performer=ConversationPerformer.LAB,
        domain=_DOMAIN,
    )
    assert posted is None
    bot.send_message.assert_not_awaited()
    bot.delete_message.assert_awaited_once()
    assert await session.get_thread_msg_id(_TID, _CID, "lab") is None


async def test_a_read_leaves_the_other_performers_anchor_alone(
    redis: FakeRedis,
) -> None:
    session = RedisPotentialSession(redis)
    await session.save_thread_msg_id(_TID, _CID, "lab", 1)
    await session.save_thread_msg_id(_TID, _CID, "doctor_1st", 2)
    await session.clear_thread_msg_id(_TID, _CID, "lab")
    assert await session.get_thread_msg_id(_TID, _CID, "lab") is None
    assert await session.get_thread_msg_id(_TID, _CID, "doctor_1st") == 2


async def test_the_conversation_key_shape(redis: FakeRedis) -> None:
    assert conversation_key(_TID, _CID, "lab") == f"{_TID}:101:lab"
    # C16: a girl-less thread has no contact to key on
    assert conversation_key(_TID, 0, "lab") == f"{_TID}:general:lab"


async def test_a_burst_of_five_replies_reposts_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """grill §5.7 — five lab messages inside the window are ONE repost."""
    monkeypatch.setattr(thread, "THREAD_REPOST_DEBOUNCE_S", 0.05)
    calls: list[int] = []

    async def _post() -> None:
        calls.append(1)

    for _ in range(5):
        schedule_thread_repost(
            _post, telegram_id=_TID, contact_id=_CID, performer="lab"
        )
    await drain_thread_reposts()
    assert calls == [1]


async def test_two_performers_debounce_independently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(thread, "THREAD_REPOST_DEBOUNCE_S", 0.05)
    seen: list[str] = []

    def _factory(name: str) -> Any:
        async def _post() -> None:
            seen.append(name)

        return _post

    schedule_thread_repost(
        _factory("lab"), telegram_id=_TID, contact_id=_CID, performer="lab"
    )
    schedule_thread_repost(
        _factory("doc"), telegram_id=_TID, contact_id=_CID, performer="doctor_1st"
    )
    await drain_thread_reposts()
    assert sorted(seen) == ["doc", "lab"]


async def test_a_failing_repost_pages_instead_of_dying_silently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A supervised background task — never a bare fire-and-forget."""
    import structlog.testing

    monkeypatch.setattr(thread, "THREAD_REPOST_DEBOUNCE_S", 0.01)

    async def _boom() -> None:
        raise RuntimeError("telegram down")

    with structlog.testing.capture_logs() as logs:
        schedule_thread_repost(
            _boom, telegram_id=_TID, contact_id=_CID, performer="lab"
        )
        await drain_thread_reposts()
        await asyncio.sleep(0)
    assert any(
        e["event"] == "thread_repost_failed" and e["log_level"] == "error" for e in logs
    )


async def test_the_read_button_appends_conversation_read(
    redis: FakeRedis,
) -> None:
    """[Прочитано] closes the round; the badge drops to zero with it."""
    from apps.potential.services.track_state.fold import fold_card_states

    events = [_lab_event(1), _lab_event(2)]
    assert fold_card_states(events, now=date(2026, 7, 29)).unseen_lab_msgs == 2
    read = CandidateEvent(
        id=3,
        contact_id=_CID,
        event_type=EventType.CONVERSATION_READ,
        payload={"performer": "lab", "up_to_event_id": 2},
        created_at=datetime(2026, 7, 29, tzinfo=UTC),
        created_by=_TID,
    )
    assert fold_card_states([*events, read], now=date(2026, 7, 29)).unseen_lab_msgs == 0


async def test_a_read_kills_the_conversations_links(redis: FakeRedis) -> None:
    from libs.files.link_tokens import LinkTarget

    links = LinkTokenService(redis)
    key = conversation_key(_TID, _CID, "lab")
    token = await links.create(
        LinkTarget(file_id="f", kind="photo"), conversation_key=key
    )
    await links.kill_conversation(key)
    assert await links.resolve(token) is None


async def test_the_thread_renders_its_two_buttons(redis: FakeRedis) -> None:
    bot = _bot(920)
    await post_thread_fresh(
        bot,
        RedisPotentialSession(redis),
        LinkTokenService(redis),
        telegram_id=_TID,
        contact_id=_CID,
        events=[_lab_event(1)],
        performer=ConversationPerformer.LAB,
        domain=_DOMAIN,
    )
    kb = bot.send_message.await_args.kwargs["reply_markup"]
    assert [b.text for b in kb.inline_keyboard[0]] == ["Ответить", "Прочитано"]
    assert bot.send_message.await_args.kwargs["parse_mode"] == "HTML"


async def test_the_thread_router_registers_both_buttons() -> None:
    """Both acts must be routed — a missing one is a dead button on screen."""
    router = thread.create_thread_router()
    handlers = router.callback_query.handlers
    assert len(handlers) == 2
    names = {h.callback.__name__ for h in handlers}
    assert names == {"on_thread_read", "on_thread_reply"}


async def test_reply_anchor_is_the_newest_incoming_message(
    redis: FakeRedis,
) -> None:
    """[Ответить] quotes the counterpart's LATEST message, not the first."""
    card = _card(
        [
            _lab_event(1, topic_message_id=501),
            _lab_event(2, topic_message_id=502),
        ]
    )
    assert thread._reply_anchor(card, ConversationPerformer.LAB) == 502


async def test_reply_anchor_is_none_when_nothing_incoming(
    redis: FakeRedis,
) -> None:
    """A round of only the manager's own words has nothing to quote."""
    card = _card([_lab_event(1, direction="manager")])
    assert thread._reply_anchor(card, ConversationPerformer.LAB) is None


async def test_reply_anchor_survives_a_message_without_topic_id(
    redis: FakeRedis,
) -> None:
    """A legacy incoming row without `topic_message_id` → no quote, no crash."""
    card = _card([_lab_event(1)])
    assert thread._reply_anchor(card, ConversationPerformer.LAB) is None


async def test_the_repost_helper_is_drained_by_the_mock_server() -> None:
    """testing.md §21 — a new fire-and-forget poster MUST join the drain, or
    renders complete after fixture teardown and the harness disconnects."""
    from pathlib import Path

    src = (
        Path(__file__).resolve().parents[7] / "tests/mock_server/client.py"
    ).read_text(encoding="utf-8")
    assert "drain_thread_reposts" in src

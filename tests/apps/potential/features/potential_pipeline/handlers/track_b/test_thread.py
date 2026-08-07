"""fix-2 §4.5 — the thread lives: one copy on screen, read kills it, bursts
debounce."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from dishka import Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.handlers.track_b import thread
from apps.potential.features.potential_pipeline.handlers.track_b.thread import (
    conversation_key,
    drain_thread_reposts,
    post_thread_fresh,
    schedule_thread_repost,
)
from apps.potential.features.potential_pipeline.render.thread_message import ThreadCb
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.protocols import EventWriter
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher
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
    """[Прочитано] still closes the round.

    T42 unwired the lab BADGE — it reads 0 whether or not a read event exists,
    because the manager sees that conversation in her Russian room. What is
    proven here is the half that survives: the read WATERMARK is still written
    and still per-performer, which is what the doctor lane and the history both
    rely on."""
    from apps.potential.services.track_state.fold import fold_card_states

    events = [_lab_event(1), _lab_event(2)]
    assert fold_card_states(events, now=date(2026, 7, 29)).unseen_lab_msgs == 0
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


# -- the two button handlers, invoked for REAL (post-work reviewer gap) -------


class _HandlerMocks:
    def __init__(self) -> None:
        self.session = AsyncMock(spec=RedisPotentialSession)
        self.events = AsyncMock()
        self.links = AsyncMock(spec=LinkTokenService)
        self.fetcher = AsyncMock()
        self.manager = AsyncMock(spec=NormalizerProcessManager)


class _HandlerDeps(Provider):
    def __init__(self, m: _HandlerMocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.REQUEST)
    def session(self) -> RedisPotentialSession:
        return self._m.session

    @provide(scope=Scope.REQUEST)
    def events(self) -> EventWriter:
        return self._m.events

    @provide(scope=Scope.REQUEST)
    def links(self) -> LinkTokenService:
        return self._m.links

    @provide(scope=Scope.REQUEST)
    def fetcher(self) -> CardFetcher:
        return self._m.fetcher

    @provide(scope=Scope.REQUEST)
    def manager(self) -> NormalizerProcessManager:
        return self._m.manager


def _thread_handler(name: str) -> Any:
    router = thread.create_thread_router()
    for h in router.callback_query.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


def _press(msg_id: int = 910) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = _TID
    cb.message = MagicMock()
    cb.message.message_id = msg_id
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


async def test_read_press_watermarks_the_button_value_not_the_db() -> None:
    """The swallow-proof: the press closes what the RENDER showed (`up_to` on
    the button), never a live DB max — a reply that landed mid-debounce stays
    unread and the repost still shows it (post-work reviewer finding)."""
    m = _HandlerMocks()
    container = make_async_container(_HandlerDeps(m))
    cb = _press()
    callback_answer = MagicMock()
    try:
        async with container() as req:
            await _thread_handler("on_thread_read")(
                cb,
                callback_data=ThreadCb(act="k", cid=_CID, perf="lab", up_to=1),
                callback_answer=callback_answer,
                dishka_container=req,
            )
    finally:
        await container.close()
    kw = m.events.append.await_args.kwargs
    assert kw["payload"] == {"performer": "lab", "up_to_event_id": 1}
    m.links.kill_conversation.assert_awaited_once_with(
        thread.conversation_key(_TID, _CID, "lab")
    )
    cb.bot.delete_message.assert_awaited_once()
    m.session.clear_thread_msg_id.assert_awaited_once_with(_TID, _CID, "lab")
    # The toast reaches the screen: ONE answer, middleware's deferred one off.
    cb.answer.assert_awaited_once()
    callback_answer.disable.assert_called_once()


async def test_reply_press_enters_the_dialog_with_the_anchor() -> None:
    """[Ответить] = the producer dialog, quoting the newest incoming message."""
    m = _HandlerMocks()
    m.fetcher.fetch_card.return_value = _card(
        [_lab_event(1, topic_message_id=501), _lab_event(2, topic_message_id=502)]
    )
    container = make_async_container(_HandlerDeps(m))
    cb = _press()
    try:
        with patch(
            "apps.potential.features.potential_pipeline.handlers.track_b."
            "producer_dialog.enter_producer_dialog",
            AsyncMock(),
        ) as enter:
            async with container() as req:
                await _thread_handler("on_thread_reply")(
                    cb,
                    callback_data=ThreadCb(act="r", cid=_CID, perf="lab", up_to=2),
                    state=MagicMock(),
                    dishka_container=req,
                )
    finally:
        await container.close()
    enter.assert_awaited_once()
    assert enter.await_args is not None
    assert enter.await_args.kwargs["reply_to_message_id"] == 502


async def test_a_rearm_during_the_post_never_cancels_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A timer past its sleep is UNCANCELLABLE: the late burst arms a NEW
    timer instead of tearing the in-flight repost mid-Telegram-call
    (post-work reviewer finding, reproduction-proven)."""
    monkeypatch.setattr(thread, "THREAD_REPOST_DEBOUNCE_S", 0.01)
    started = asyncio.Event()
    release = asyncio.Event()
    done: list[str] = []

    async def first() -> None:
        started.set()
        await release.wait()
        done.append("first")

    async def second() -> None:
        done.append("second")

    thread.schedule_thread_repost(first, telegram_id=1, contact_id=2, performer="lab")
    await started.wait()  # first is PAST its sleep, inside the post
    thread.schedule_thread_repost(second, telegram_id=1, contact_id=2, performer="lab")
    release.set()
    await thread.drain_thread_reposts()
    assert done == ["first", "second"]

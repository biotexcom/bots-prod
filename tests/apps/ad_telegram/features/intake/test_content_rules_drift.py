"""Drift-lock: text states allow text; confirm + done block all content types.

`done` blocks EVERY content type (allowed == frozenset()): the global
ContentFilterMiddleware replies with the post-submit hint and auto-deletes both
messages. No terminal handler — the middleware owns post-submit responses.
"""

from __future__ import annotations

import pytest
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.ad_telegram.features.intake import setup
from apps.ad_telegram.features.intake.states import AdIntakeSG
from apps.ad_telegram.repositories.redis_ad_session import RedisAdSession
from libs.middleware import ContentFilterMiddleware


class _Infra(Provider):
    scope = Scope.APP

    def __init__(self, bot: Bot) -> None:
        super().__init__()
        self._bot = bot

    @provide
    def bot(self) -> Bot:
        return self._bot

    @provide
    def storage(self) -> BaseStorage:
        return MemoryStorage()

    @provide
    def session(self) -> RedisAdSession:
        return RedisAdSession(FakeRedis(server=FakeServer(), decode_responses=True))


@pytest.mark.asyncio
async def test_every_text_state_registered_done_absent() -> None:
    bot = Bot(token="123:abc")
    container = make_async_container(_Infra(bot))
    content_mw = ContentFilterMiddleware(default_msg=lambda: "x")
    try:
        await setup(container, content_mw)
    finally:
        await container.close()
        await bot.session.close()

    text_states = [
        AdIntakeSG.waiting_name,
        AdIntakeSG.waiting_age,
        AdIntakeSG.waiting_phone,
        AdIntakeSG.editing_name,
        AdIntakeSG.editing_age,
        AdIntakeSG.editing_phone,
    ]
    for st in text_states:
        assert st.state in content_mw._rules
        assert "text" in content_mw._rules[st.state].allowed
    assert AdIntakeSG.waiting_confirm.state in content_mw._rules
    assert AdIntakeSG.waiting_confirm.state and (
        content_mw._rules[AdIntakeSG.waiting_confirm.state].allowed == frozenset()
    )
    # done blocks ALL content types → middleware replies with the post-submit
    # hint for any post-submit message (text, photo, video, …).
    assert AdIntakeSG.done.state in content_mw._rules
    assert AdIntakeSG.done.state and (
        content_mw._rules[AdIntakeSG.done.state].allowed == frozenset()
    )

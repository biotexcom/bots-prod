"""§11.8: the bot's Telegram request timeout is strictly < the 60s FSM lock TTL,
so a hung Telegram call fails before the lock auto-expires → no LockNotOwnedError."""

from __future__ import annotations

import os

from libs.core.config import Settings
from libs.providers.infra import InfraProvider


def test_bot_total_timeout_below_lock_ttl() -> None:
    settings = Settings(_env_file=os.environ.get("ENV_FILE", ".env.test"))
    bot = InfraProvider().bot(settings)
    total = bot.session.timeout  # AiohttpSession.timeout (seconds)
    assert total is not None and total < 60

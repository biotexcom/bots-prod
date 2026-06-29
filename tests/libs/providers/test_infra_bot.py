"""LAB2b: the Bot routes through the self-hosted local Bot API server when
`lab.bot_api_base_url` is set (is_local=True → >20 MB downloads + on-disk paths);
otherwise it uses today's cloud session."""

from __future__ import annotations

from libs.core.config import LabBindingConfig, Settings
from libs.providers.infra import InfraProvider


def _settings(base_url: str) -> Settings:
    return Settings(
        _env_file=None,
        debug=True,
        bot_token="123:abc",
        database_url="postgresql://x",
        lab=LabBindingConfig(bot_api_base_url=base_url),
    )


def test_bot_uses_local_api_server_when_base_url_set() -> None:
    bot = InfraProvider().bot(_settings("http://telegram-bot-api:8081"))
    assert bot.session.api.is_local is True
    assert "telegram-bot-api:8081" in bot.session.api.base


def test_bot_uses_cloud_session_when_base_url_empty() -> None:
    bot = InfraProvider().bot(_settings(""))
    assert bot.session.api.is_local is False

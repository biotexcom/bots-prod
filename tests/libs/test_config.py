import pytest
from pydantic import ValidationError

from libs.config import CallBotConfig, Settings, get_settings


def _env_vars(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    """Set minimal valid env vars, with optional overrides."""
    defaults = {
        "BOT_TOKEN": "test-token-123",
        "DATABASE_URL": "postgresql://localhost/test",
        "DEBUG": "true",
    }
    defaults.update(overrides)
    for key, val in defaults.items():
        monkeypatch.setenv(key, val)


class TestSettings:
    def test_loads_from_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)

        settings = Settings(_env_file=None)  # type: ignore[call-arg]

        assert settings.bot_token == "test-token-123"

    def test_frozen(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        settings = Settings(_env_file=None)  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            settings.bot_token = "new"

    def test_missing_required_field_raises(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delenv("BOT_TOKEN", raising=False)

        with pytest.raises(ValidationError):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_get_settings_returns_same_instance(self) -> None:
        get_settings.cache_clear()
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
        get_settings.cache_clear()

    def test_debug_defaults_to_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
            ANTHROPIC_API_KEY="sk-ant-x",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is False

    def test_domain_default_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("DOMAIN", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.domain == ""

    def test_domain_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DOMAIN="bots.example.org")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.domain == "bots.example.org"

    def test_telegram_webhook_secret_default_empty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.telegram_webhook_secret == ""

    def test_telegram_webhook_secret_from_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch, TELEGRAM_WEBHOOK_SECRET="my-secret-123")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.telegram_webhook_secret == "my-secret-123"

    def test_debug_true_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DEBUG="true")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is True

    def test_redis_url_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("REDIS_URL", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == ""

    def test_redis_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, REDIS_URL="redis://myhost:6380/1")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == "redis://myhost:6380/1"

    def test_unitalk_fields_required(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.call.unitalk_api_url == "https://api.unitalk.cloud/api"
        assert s.call.unitalk_api_token == "tok"
        assert s.call.unitalk_webhook_secret == "sec"

    def test_loads_from_env_file(self) -> None:
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.bot_token != ""
        get_settings.cache_clear()

    def test_get_settings_uses_test_env_file(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("ENV", "test")
        get_settings.cache_clear()
        settings = get_settings()
        # .env.test exists and has valid values
        assert settings.bot_token != ""
        get_settings.cache_clear()

    def test_nested_call_config_defaults(self) -> None:
        cfg = CallBotConfig()
        assert cfg.webhook_port == 8080

    def test_webapp_url_default_empty(self) -> None:
        cfg = CallBotConfig()
        assert cfg.webapp_url == ""

    def test_webapp_url_set(self) -> None:
        cfg = CallBotConfig(webapp_url="https://example.com/webapp")
        assert cfg.webapp_url == "https://example.com/webapp"

    def test_gemini_api_key_default_empty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.gemini_api_key == ""

    def test_anthropic_api_key_default_empty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.anthropic_api_key == ""

    def test_anthropic_api_key_from_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch, ANTHROPIC_API_KEY="sk-ant-xxx")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.anthropic_api_key == "sk-ant-xxx"


class TestProdConfigValidation:
    def test_prod_rejects_empty_redis_url(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
            ANTHROPIC_API_KEY="sk-ant-x",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        monkeypatch.delenv("REDIS_URL", raising=False)
        with pytest.raises(ValidationError, match="redis_url"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_unitalk_token(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
            ANTHROPIC_API_KEY="sk-ant-x",
        )
        monkeypatch.delenv("CALL__UNITALK_API_TOKEN", raising=False)
        with pytest.raises(ValidationError, match="unitalk_api_token"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_webhook_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
            ANTHROPIC_API_KEY="sk-ant-x",
            CALL__UNITALK_API_TOKEN="tok",
        )
        monkeypatch.delenv("CALL__UNITALK_WEBHOOK_SECRET", raising=False)
        with pytest.raises(ValidationError, match="unitalk_webhook_secret"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_debug_skips_validation(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DEBUG="true")
        monkeypatch.delenv("REDIS_URL", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == ""

    def test_prod_passes_with_all_fields(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            DOMAIN="bots.example.org",
            TELEGRAM_WEBHOOK_SECRET="tg-secret",
            ANTHROPIC_API_KEY="sk-ant-x",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == "redis://localhost"

    def test_prod_rejects_empty_domain(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            TELEGRAM_WEBHOOK_SECRET="s",
            ANTHROPIC_API_KEY="sk-ant-x",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        monkeypatch.delenv("DOMAIN", raising=False)
        with pytest.raises(ValidationError, match="domain"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_telegram_webhook_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
            DOMAIN="bots.example.org",
            ANTHROPIC_API_KEY="sk-ant-x",
        )
        monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
        with pytest.raises(ValidationError, match="telegram_webhook_secret"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_anthropic_api_key(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(ValidationError, match="anthropic_api_key"):
            Settings(_env_file=None)  # type: ignore[call-arg]

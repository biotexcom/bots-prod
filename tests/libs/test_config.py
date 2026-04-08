import pytest
from pydantic import ValidationError

from libs.config import CallBotConfig, Settings, VisaBotConfig, get_settings


def _env_vars(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    """Set minimal valid env vars, with optional overrides."""
    defaults = {
        "BOT_TOKEN": "test-token-123",
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_KEY": "test-key-abc",
        "DATABASE_URL": "postgresql://localhost/test",
        "CALL__TOPIC_GROUP_ID": "-1001234567890",
        "CALL__TOPIC_THREAD_ID": "42",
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
        assert settings.supabase_url == "https://test.supabase.co"
        assert settings.supabase_key == "test-key-abc"
        assert settings.call.topic_group_id == -1001234567890
        assert settings.call.topic_thread_id == 42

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
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_KEY", raising=False)
        monkeypatch.delenv("CALL__TOPIC_GROUP_ID", raising=False)
        monkeypatch.delenv("CALL__TOPIC_THREAD_ID", raising=False)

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
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
            GOOGLE_SERVICE_ACCOUNT_PATH="/app/sa.json",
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
        assert settings.supabase_url != ""
        assert settings.bot_token != ""
        get_settings.cache_clear()

    def test_aws_textract_field_names(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            AWS_TEXTRACT_ACCESS_KEY_ID="ak",
            AWS_TEXTRACT_SECRET_ACCESS_KEY="sk",
            AWS_TEXTRACT_REGION_NAME="eu-west-1",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.aws_textract_access_key_id == "ak"
        assert s.aws_textract_secret_access_key == "sk"
        assert s.aws_textract_region_name == "eu-west-1"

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
        assert cfg.topic_group_id is None

    def test_webapp_url_default_empty(self) -> None:
        cfg = CallBotConfig()
        assert cfg.webapp_url == ""

    def test_webapp_url_set(self) -> None:
        cfg = CallBotConfig(webapp_url="https://example.com/webapp")
        assert cfg.webapp_url == "https://example.com/webapp"

    def test_ocr_fields_on_root_settings(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("AWS_TEXTRACT_ACCESS_KEY_ID", raising=False)
        monkeypatch.delenv("AWS_TEXTRACT_SECRET_ACCESS_KEY", raising=False)
        monkeypatch.delenv("AWS_TEXTRACT_REGION_NAME", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.gemini_api_key == ""
        assert s.aws_textract_access_key_id == ""
        assert s.aws_textract_secret_access_key == ""
        assert s.aws_textract_region_name == ""


class TestProdConfigValidation:
    def test_prod_rejects_empty_redis_url(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            DOMAIN="x",
            TELEGRAM_WEBHOOK_SECRET="s",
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
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
            GOOGLE_SERVICE_ACCOUNT_PATH="/app/sa.json",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == "redis://localhost"

    def test_prod_rejects_empty_domain(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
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
        )
        monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
        with pytest.raises(ValidationError, match="telegram_webhook_secret"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_google_service_account_path(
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
        monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_PATH", raising=False)
        with pytest.raises(ValidationError, match="google_service_account_path"):
            Settings(_env_file=None)  # type: ignore[call-arg]


class TestVisaBotConfig:
    def test_defaults_all_none(self) -> None:
        cfg = VisaBotConfig()
        assert cfg.topic_group_id is None
        assert cfg.topic_thread_id is None

    def test_frozen(self) -> None:
        cfg = VisaBotConfig()
        with pytest.raises(ValidationError):
            cfg.topic_group_id = 123

    def test_settings_visa_nested(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            **{"VISA__TOPIC_GROUP_ID": "-100999", "VISA__TOPIC_THREAD_ID": "7"},
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.visa.topic_group_id == -100999
        assert s.visa.topic_thread_id == 7

    def test_settings_visa_defaults(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("VISA__TOPIC_GROUP_ID", raising=False)
        monkeypatch.delenv("VISA__TOPIC_THREAD_ID", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.visa.topic_group_id is None
        assert s.visa.topic_thread_id is None

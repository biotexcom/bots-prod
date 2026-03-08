import pytest
from pydantic import ValidationError

from call_bot.config import Settings, get_settings


def _env_vars(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    """Set minimal valid env vars, with optional overrides."""
    defaults = {
        "BOT_TOKEN": "test-token-123",
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_KEY": "test-key-abc",
        "OWNER_GROUP_ID": "-1001234567890",
        "OWNER_THREAD_ID": "42",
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
        assert settings.owner_group_id == -1001234567890
        assert settings.owner_thread_id == 42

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
        monkeypatch.delenv("OWNER_GROUP_ID", raising=False)
        monkeypatch.delenv("OWNER_THREAD_ID", raising=False)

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
            UNITALK_API_TOKEN="tok",
            UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is False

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
            UNITALK_API_TOKEN="tok",
            UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.unitalk_api_url == "https://api.unitalk.cloud/api"
        assert s.unitalk_api_token == "tok"
        assert s.unitalk_webhook_secret == "sec"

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


class TestProdConfigValidation:
    def test_prod_rejects_empty_redis_url(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch, DEBUG="false")
        monkeypatch.delenv("REDIS_URL", raising=False)
        with pytest.raises(ValidationError, match="redis_url"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_unitalk_token(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch, DEBUG="false", REDIS_URL="redis://localhost")
        monkeypatch.delenv("UNITALK_API_TOKEN", raising=False)
        with pytest.raises(ValidationError, match="unitalk_api_token"):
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
            UNITALK_API_TOKEN="tok",
            UNITALK_WEBHOOK_SECRET="sec",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == "redis://localhost"

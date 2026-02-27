import pytest
from pydantic import ValidationError

from call_bot.config import Settings, get_settings


class TestSettings:
    def test_loads_from_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BOT_TOKEN", "test-token-123")
        monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
        monkeypatch.setenv("SUPABASE_KEY", "test-key-abc")
        monkeypatch.setenv("ADMIN_IDS", "[111]")
        monkeypatch.setenv("MANAGER_IDS", "[222,333]")

        settings = Settings(_env_file=None)  # type: ignore[call-arg]

        assert settings.bot_token == "test-token-123"
        assert settings.supabase_url == "https://test.supabase.co"
        assert settings.supabase_key == "test-key-abc"
        assert settings.admin_ids == [111]
        assert settings.manager_ids == [222, 333]

    def test_frozen(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BOT_TOKEN", "t")
        monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
        monkeypatch.setenv("SUPABASE_KEY", "k")
        monkeypatch.setenv("ADMIN_IDS", "[1]")
        monkeypatch.setenv("MANAGER_IDS", "[2]")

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
        monkeypatch.delenv("ADMIN_IDS", raising=False)
        monkeypatch.delenv("MANAGER_IDS", raising=False)

        with pytest.raises(ValidationError):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_get_settings_returns_same_instance(self) -> None:
        get_settings.cache_clear()
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
        get_settings.cache_clear()

    def test_debug_defaults_to_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BOT_TOKEN", "tok")
        monkeypatch.setenv("SUPABASE_URL", "http://x")
        monkeypatch.setenv("SUPABASE_KEY", "key")
        monkeypatch.setenv("ADMIN_IDS", "[1]")
        monkeypatch.setenv("MANAGER_IDS", "[2]")
        monkeypatch.delenv("DEBUG", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is False

    def test_debug_true_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BOT_TOKEN", "tok")
        monkeypatch.setenv("SUPABASE_URL", "http://x")
        monkeypatch.setenv("SUPABASE_KEY", "key")
        monkeypatch.setenv("ADMIN_IDS", "[1]")
        monkeypatch.setenv("MANAGER_IDS", "[2]")
        monkeypatch.setenv("DEBUG", "true")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is True

    def test_loads_from_env_file(self) -> None:
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.supabase_url != ""
        assert settings.bot_token != ""
        get_settings.cache_clear()

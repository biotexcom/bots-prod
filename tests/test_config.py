import pytest
from pydantic import ValidationError

from call_bot.config import Settings


class TestSettings:
    def test_loads_from_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BOT_TOKEN", "test-token-123")
        monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
        monkeypatch.setenv("SUPABASE_KEY", "test-key-abc")
        monkeypatch.setenv("ADMIN_IDS", "[111]")
        monkeypatch.setenv("MANAGER_IDS", "[222,333]")

        settings = Settings()  # type: ignore[call-arg]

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

        settings = Settings()  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            settings.bot_token = "new"

    def test_missing_required_field_raises(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BOT_TOKEN", raising=False)
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_KEY", raising=False)
        monkeypatch.delenv("ADMIN_IDS", raising=False)
        monkeypatch.delenv("MANAGER_IDS", raising=False)

        with pytest.raises(ValidationError):
            Settings()  # type: ignore[call-arg]

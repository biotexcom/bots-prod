from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(frozen=True)

    bot_token: str
    supabase_url: str
    supabase_key: str
    admin_ids: list[int]
    manager_ids: list[int]

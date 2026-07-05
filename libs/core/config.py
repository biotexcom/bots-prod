"""Application settings — shared + per-domain nested config."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root (dev `/root/clinic-bot`, prod `/app`). `parents[2]` from
# `libs/core/config.py` = the repo root, where the tracked `ai/` brain tree +
# the `.env` / `.env.test` files live. (Post-reorg `parent.parent` gave `libs/`
# — a latent quirk that broke env-file loading; everything now uses REPO_ROOT.)
REPO_ROOT = Path(__file__).resolve().parents[2]


class CallBotConfig(BaseModel):
    """Call-bot domain settings (env prefix: CALL__)."""

    model_config = ConfigDict(frozen=True)

    # Unitalk telephony API
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080

    # Mini App URL (webapp served by FastAPI StaticFiles)
    webapp_url: str = ""


class LabBindingConfig(BaseModel):
    """Lab INFRA settings (env prefix: LAB__). Lab IDENTITY (id/name/group/
    topic/panel/operators) moved to the DB registry `call_bot.lab_partners`
    (mig 019, 1c §4.9) — adding a lab = an INSERT + restart, no env change."""

    model_config = ConfigDict(frozen=True)

    # LAB2b: base URL of the self-hosted local Bot API server (env
    # LAB__BOT_API_BASE_URL). Empty → cloud Bot API session (20 MB download cap; a
    # video would fail get_file and park). Set → Bot uses TelegramAPIServer(
    # is_local=True) so УЗИ videos download past the 20 MB cap and ffmpeg reads the
    # on-disk path. LAB2c runs a local server in dev too (parity), so dev normally
    # sets this.
    bot_api_base_url: str = ""
    # LAB2c: the local Bot API server's work dir (where it stores downloaded
    # files). Prod = the shared-volume path; dev overrides via LAB__BOT_API_WORK_DIR
    # to the identical home-dir bind-mount path (see deployment/dev/compose.dev.yaml).
    # The orphan sweep prunes stale files under this root. Pydantic coerces the env
    # string to Path (no existence check — the dir is absent in cloud/test).
    bot_api_work_dir: Path = Path("/var/lib/telegram-bot-api")


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=REPO_ROOT / ".env",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    # App mode
    debug: bool = False

    # Telegram bot
    bot_token: str

    # Redis (FSM storage + webhook results)
    redis_url: str = ""

    # Postgres (asyncpg) — call_bot direct DB access
    database_url: str

    # Telegram webhook
    domain: str = ""
    telegram_webhook_secret: str = ""
    # Pin setWebhook to a fixed IPv4 (skips DuckDNS resolution on Telegram's
    # side). Empty → DNS fallback (today's behaviour). Optional — NOT in the
    # prod-required validator; operator sets TELEGRAM_WEBHOOK_IP in prod .env.
    telegram_webhook_ip: str = ""

    # Brain dirs default into the in-repo `ai/` tree (no env needed). An env var
    # (`QA_PROJECT_PATH` etc.) still overrides — e.g. to point at a relocated tree.
    # Q&A assistant — brain dir.
    qa_project_path: str = str(REPO_ROOT / "ai/surfaces/qa-assistant")

    # Potential normalizer — brain dir.
    potential_normalizer_project_path: str = str(
        REPO_ROOT / "ai/surfaces/potential-normalizer"
    )

    # Document-reader surface — brain dir (read_file vision adapter).
    document_reader_project_path: str = str(REPO_ROOT / "ai/mcp/document-reader")

    # Lab-operator surface — brain dir.
    lab_operator_project_path: str = str(REPO_ROOT / "ai/surfaces/lab-operator")

    # Gemini cross-vendor reviewer (dev tool — Vertex service-account path).
    # Empty creds/project by default; the client builder fail-fasts if a real
    # run leaves them unset (see libs/llm/gemini/client.py). Do NOT reuse
    # GEMINI_API_KEY (the AI-Studio OCR key) — Vertex uses ADC only.
    gemini_project: str = ""
    gemini_location: str = "global"
    gemini_model: str = "gemini-3.1-pro-preview"
    # 1d C6: the capture classifier's model (foundation §7 — Flash for cheap
    # labels); document READS stay on gemini_model.
    gemini_flash_model: str = "gemini-3.5-flash"
    google_application_credentials: str = ""
    gemini_ledger_path: str = "docs/development/gemini-costs.csv"
    gemini_reviewer_project_path: str = str(REPO_ROOT / "ai/surfaces/gemini-reviewer")

    # Conduit total-capture GCS archive (foundation §10). prod
    # `clinic-bot-files-prod` / dev `clinic-bot-files-dev`; empty by default →
    # GcsStore fail-fasts at resolution, like build_gemini_client.
    gcs_files_bucket: str = ""

    # Error topic for error alerts → Telegram
    error_topic_group_id: int = 0
    error_topic_id: int = 0

    # Call-bot domain config
    call: CallBotConfig = CallBotConfig()

    # Lab group binding (medtrack lab side)
    lab: LabBindingConfig = LabBindingConfig()

    @property
    def ai_root(self) -> Path:
        return REPO_ROOT / "ai"

    @model_validator(mode="after")
    def _check_prod_required(self) -> Self:
        if self.debug:
            return self
        required = {
            "redis_url": self.redis_url,
            "domain": self.domain,
            "telegram_webhook_secret": self.telegram_webhook_secret,
            "call.unitalk_api_token": self.call.unitalk_api_token,
            "call.unitalk_webhook_secret": self.call.unitalk_webhook_secret,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            msg = f"Required in production (debug=False): {', '.join(missing)}"
            raise ValueError(msg)
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Call get_settings.cache_clear() in tests."""
    if os.getenv("ENV") == "test":
        return Settings(_env_file=REPO_ROOT / ".env.test")
    return Settings()

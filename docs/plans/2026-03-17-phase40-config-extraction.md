# Phase 40: Config extraction to libs/

**Date:** 2026-03-17
**Goal:** Move `call_bot/config.py` → `libs/config.py`. Introduce nested `CallBotConfig(BaseModel)` inside `Settings(BaseSettings)` with `env_nested_delimiter="__"`. Update `.env.test`, all imports, all tests.
**Source:** `docs/plans/2026-03-13-monorepo-libs-extraction.md`, Пункт 2 (Фаза C1).

---

## Design decisions

### Nested config with `env_nested_delimiter="__"`
`CallBotConfig(BaseModel, frozen=True)` holds all call-bot-specific fields. `Settings.call` provides typed access. Pydantic-settings automatically parses `CALL__TOPIC_GROUP_ID` → `settings.call.topic_group_id`.

**Top-level (shared across future bots):** `debug`, `bot_token`, `supabase_url`, `supabase_key`, `redis_url`.
**CallBotConfig:** everything else — topic IDs, Unitalk, OCR, ngrok, dev seeds, webhook port, SIP line.

### No VisaBotConfig yet
visa-bot doesn't exist. Adding it now violates YAGNI. Add when visa-bot phase starts.

### Field renaming
`owner_group_id` → `topic_group_id`, `owner_thread_id` → `topic_thread_id`. These names describe what they are (topic config), not who owns them. All other fields keep their names under the `call` namespace.

### `notify_error_topic` stays as-is
Signature stays `(bot, settings, error_text)` — the primitives refactor (Пункт 6) belongs to Phase 42 (middleware extraction). Phase 40 only updates field access inside the function.

---

## Field mapping

| Old (flat) | New (nested) | Env var |
|---|---|---|
| `settings.bot_token` | `settings.bot_token` | `BOT_TOKEN` |
| `settings.supabase_url` | `settings.supabase_url` | `SUPABASE_URL` |
| `settings.supabase_key` | `settings.supabase_key` | `SUPABASE_KEY` |
| `settings.redis_url` | `settings.redis_url` | `REDIS_URL` |
| `settings.debug` | `settings.debug` | `DEBUG` |
| `settings.owner_group_id` | `settings.call.topic_group_id` | `CALL__TOPIC_GROUP_ID` |
| `settings.owner_thread_id` | `settings.call.topic_thread_id` | `CALL__TOPIC_THREAD_ID` |
| `settings.error_topic_id` | `settings.call.error_topic_id` | `CALL__ERROR_TOPIC_ID` |
| `settings.unitalk_api_url` | `settings.call.unitalk_api_url` | `CALL__UNITALK_API_URL` |
| `settings.unitalk_api_token` | `settings.call.unitalk_api_token` | `CALL__UNITALK_API_TOKEN` |
| `settings.unitalk_webhook_secret` | `settings.call.unitalk_webhook_secret` | `CALL__UNITALK_WEBHOOK_SECRET` |
| `settings.webhook_port` | `settings.call.webhook_port` | `CALL__WEBHOOK_PORT` |
| `settings.sip_line` | `settings.call.sip_line` | `CALL__SIP_LINE` |
| `settings.ngrok_auth_token` | `settings.call.ngrok_auth_token` | `CALL__NGROK_AUTH_TOKEN` |
| `settings.ngrok_domain` | `settings.call.ngrok_domain` | `CALL__NGROK_DOMAIN` |
| `settings.owner_telegram_id` | `settings.call.owner_telegram_id` | `CALL__OWNER_TELEGRAM_ID` |
| `settings.trainee_telegram_id` | `settings.call.trainee_telegram_id` | `CALL__TRAINEE_TELEGRAM_ID` |
| `settings.gemini_api_key` | `settings.call.gemini_api_key` | `CALL__GEMINI_API_KEY` |
| `settings.aws_textract_access_key_id` | `settings.call.aws_textract_access_key_id` | `CALL__AWS_TEXTRACT_ACCESS_KEY_ID` |
| `settings.aws_textract_secret_access_key` | `settings.call.aws_textract_secret_access_key` | `CALL__AWS_TEXTRACT_SECRET_ACCESS_KEY` |
| `settings.aws_textract_region_name` | `settings.call.aws_textract_region_name` | `CALL__AWS_TEXTRACT_REGION_NAME` |

---

## Task A: Create `libs/config.py`

**Create** `libs/config.py`:

```python
"""Application settings — shared + per-domain nested config."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Self

BASE_DIR = Path(__file__).resolve().parent.parent


class CallBotConfig(BaseModel):
    """Call-bot domain settings (env prefix: CALL__)."""

    model_config = ConfigDict(frozen=True)

    # Topic (group thread for admin commands)
    topic_group_id: int | None = None
    topic_thread_id: int | None = None
    error_topic_id: int | None = None

    # Unitalk telephony API
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080

    # SIP line for outbound calls
    sip_line: str | None = None

    # ngrok dev tunnel
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None

    # Dev bootstrap (seed managers on startup)
    owner_telegram_id: int | None = None
    trainee_telegram_id: int | None = None

    # OCR services (AWS Textract + Google Gemini)
    gemini_api_key: str = ""
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = "us-east-1"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=BASE_DIR / ".env",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    # App mode
    debug: bool = False

    # Telegram bot
    bot_token: str

    # Supabase
    supabase_url: str
    supabase_key: str

    # Redis (FSM storage + webhook results)
    redis_url: str = ""

    # Call-bot domain config
    call: CallBotConfig = CallBotConfig()

    @model_validator(mode="after")
    def _check_prod_required(self) -> Self:
        if self.debug:
            return self
        required = {
            "redis_url": self.redis_url,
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
        return Settings(_env_file=BASE_DIR / ".env.test")  # type: ignore[call-arg]
    return Settings()  # type: ignore[call-arg]
```

**Why:** Nested model keeps domain settings grouped. `env_nested_delimiter="__"` is Pydantic-settings standard for nested env parsing. `CallBotConfig` as plain `BaseModel` (not `BaseSettings`) — correct pattern for nested sub-configs. All defaults preserved exactly as before.

---

## Task B: Update `.env.test`

Add `CALL__` prefix to all call-bot-specific env vars, keep shared vars unchanged:

```env
# App mode
DEBUG=True

# Telegram bot
BOT_TOKEN=<unchanged>

# Supabase
SUPABASE_URL=<unchanged>
SUPABASE_KEY=<unchanged>

# Redis
REDIS_URL=redis://localhost:6379/1

# --- Call-bot domain (CALL__ prefix) ---

# Topic (admin forum thread)
CALL__TOPIC_GROUP_ID=-1002948233167
CALL__TOPIC_THREAD_ID=1047
CALL__ERROR_TOPIC_ID=797

# Unitalk telephony API
CALL__UNITALK_API_URL=https://api.unitalk.cloud/api
CALL__UNITALK_API_TOKEN=<unchanged>
CALL__UNITALK_WEBHOOK_SECRET=<unchanged>
CALL__SIP_LINE=10884
CALL__WEBHOOK_PORT=8080

# ngrok dev tunnel
CALL__NGROK_AUTH_TOKEN=<unchanged>
CALL__NGROK_DOMAIN=<unchanged>

# Dev bootstrap
CALL__OWNER_TELEGRAM_ID=999999999
CALL__TRAINEE_TELEGRAM_ID=7172139170

# AWS Textract
CALL__AWS_TEXTRACT_ACCESS_KEY_ID=<unchanged>
CALL__AWS_TEXTRACT_SECRET_ACCESS_KEY=<unchanged>
CALL__AWS_TEXTRACT_REGION_NAME=eu-central-1

# Gemini
CALL__GEMINI_API_KEY=<unchanged>
```

---

## Task C: Update source files — imports + field accesses

16 source files need changes. All follow two patterns:
1. **Import**: `from call_bot.config import ...` → `from libs.config import ...`
2. **Field access**: `settings.<flat_field>` → `settings.call.<nested_field>` (per mapping table)

### C1. `main.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field accesses (7 changes):
  - `settings.unitalk_webhook_secret` → `settings.call.unitalk_webhook_secret`
  - `settings.ngrok_auth_token` → `settings.call.ngrok_auth_token` (2 occurrences)
  - `settings.webhook_port` → `settings.call.webhook_port` (3 occurrences — NgrokHook, run_webhook_server, log)
  - `settings.ngrok_domain` → `settings.call.ngrok_domain`

### C2. `call_bot/providers/infra.py`
- Import only: `from call_bot.config import Settings, get_settings` → `from libs.config import Settings, get_settings`
- No field access changes (uses `settings.bot_token`, `settings.supabase_url`, `settings.supabase_key` — all top-level)

### C3. `call_bot/providers/unitalk.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.unitalk_api_url` → `settings.call.unitalk_api_url`
  - `settings.unitalk_api_token` → `settings.call.unitalk_api_token`

### C4. `call_bot/providers/ocr.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.aws_textract_access_key_id` → `settings.call.aws_textract_access_key_id`
  - `settings.aws_textract_secret_access_key` → `settings.call.aws_textract_secret_access_key`
  - `settings.aws_textract_region_name` → `settings.call.aws_textract_region_name`
  - `settings.gemini_api_key` → `settings.call.gemini_api_key`

### C5. `call_bot/providers/webhook.py`
- Import only: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (`settings.redis_url` is top-level)

### C6. `call_bot/providers/storage.py`
- Import only: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (`settings.redis_url` is top-level)

### C7. `call_bot/providers/call_poller.py`
- Import only: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (passes `settings` as-is to `CallPollerService`)

### C8. `call_bot/common/notify_error.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.owner_group_id` → `settings.call.topic_group_id`
  - `settings.error_topic_id` → `settings.call.error_topic_id`

### C9. `call_bot/middleware/error_handler.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (passes `settings` to `notify_error_topic()`)

### C10. `call_bot/features/topic/middleware/topic_access.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field accesses:
  - `settings.owner_group_id` → `settings.call.topic_group_id`
  - `settings.owner_thread_id` → `settings.call.topic_thread_id`

### C11. `call_bot/features/topic/provide_menu.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field accesses (6 changes):
  - `settings.owner_group_id` → `settings.call.topic_group_id` (4 occurrences)
  - `settings.owner_thread_id` → `settings.call.topic_thread_id` (3 occurrences)

### C12. `call_bot/features/trainee/dialog/windows/contact_card_actions.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.sip_line` → `settings.call.sip_line`

### C13. `call_bot/services/call_poller.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (passes `self._settings` to `notify_error_topic()`)

### C14. `call_bot/services/dev_load.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.owner_telegram_id` → `settings.call.owner_telegram_id`
  - `settings.trainee_telegram_id` → `settings.call.trainee_telegram_id`

### C15. `call_bot/webhook/server.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (receives `webhook_secret` as parameter, stores `settings` as-is)

### C16. `call_bot/webhook/unitalk.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (passes `settings` to `notify_error_topic()`)

### C17. `call_bot/prod/hooks.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- Field accesses:
  - `settings.owner_group_id` → `settings.call.topic_group_id` (2 occurrences)

### C18. `call_bot/dev/hooks.py`
- Import (TYPE_CHECKING): `from call_bot.config import Settings` → `from libs.config import Settings`
- No field access changes (hooks only use settings as type annotation parameter)

---

## Task D: Update test files

### D1. `tests/conftest.py`
- Import: `from call_bot.config import Settings, get_settings` → `from libs.config import Settings, get_settings`
- No other changes (uses `settings` fixture that calls `get_settings()`, no direct field access)

### D2. `tests/test_config.py` — major rewrite
- Import: `from call_bot.config import Settings, get_settings` → `from libs.config import Settings, get_settings`
- Import: add `from libs.config import CallBotConfig`
- `_env_vars()` helper: rename env vars
  - `OWNER_GROUP_ID` → `CALL__TOPIC_GROUP_ID`
  - `OWNER_THREAD_ID` → `CALL__TOPIC_THREAD_ID`
- All flat field assertions → nested:
  - `settings.owner_group_id` → `settings.call.topic_group_id`
  - `settings.owner_thread_id` → `settings.call.topic_thread_id`
  - `settings.unitalk_api_url` → `settings.call.unitalk_api_url`
  - `settings.unitalk_api_token` → `settings.call.unitalk_api_token`
  - `settings.unitalk_webhook_secret` → `settings.call.unitalk_webhook_secret`
  - `settings.aws_textract_*` → `settings.call.aws_textract_*`
- Env var names in monkeypatch:
  - `UNITALK_API_TOKEN` → `CALL__UNITALK_API_TOKEN`
  - `UNITALK_WEBHOOK_SECRET` → `CALL__UNITALK_WEBHOOK_SECRET`
  - `AWS_TEXTRACT_*` → `CALL__AWS_TEXTRACT_*`
- Prod validation test: check nested field names in error message

### D3. `tests/middleware/test_error_handler.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings, CallBotConfig`
- All `Settings(...)` constructors: add `call=CallBotConfig(...)` for domain fields:
  ```python
  # Before:
  Settings(bot_token="test", supabase_url="http://x", supabase_key="k",
           debug=True, owner_group_id=-1001234, error_topic_id=797)
  # After:
  Settings(bot_token="test", supabase_url="http://x", supabase_key="k",
           debug=True,
           call=CallBotConfig(topic_group_id=-1001234, error_topic_id=797))
  ```

### D4. `tests/common/test_notify_error.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings, CallBotConfig`
- `_make_settings()` helper: field rename
  ```python
  # Before:
  Settings(..., owner_group_id=owner_group_id, error_topic_id=error_topic_id)
  # After:
  Settings(..., call=CallBotConfig(
      topic_group_id=topic_group_id, error_topic_id=error_topic_id))
  ```
- Parameter names: `owner_group_id` → `topic_group_id`

### D5. `tests/providers/test_infra_provider.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- No constructor changes (test resolves Settings from container, doesn't construct)

### D6. `tests/providers/test_unitalk_provider.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings, CallBotConfig`
- `_TestInfra.settings()`: add `call=CallBotConfig(...)` for domain fields
  ```python
  # Before:
  Settings(..., owner_group_id=-1001234567890, owner_thread_id=1)
  # After:
  Settings(..., call=CallBotConfig(
      topic_group_id=-1001234567890, topic_thread_id=1))
  ```

### D7. `tests/webhook/test_unitalk_handler.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings, CallBotConfig`
- `_make_settings()`: field rename
  ```python
  Settings(..., call=CallBotConfig(topic_group_id=-100, error_topic_id=1))
  ```

### D8. `tests/webhook/test_server.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings`
- `_make_settings()`: no domain fields used, no change beyond import

### D9. `tests/scenarios/test_manager_flow.py`
- Import: `from call_bot.config import Settings` → `from libs.config import Settings, CallBotConfig`
- `MockHolder.__init__`: field rename
  ```python
  # Before:
  self.settings = Settings(..., sip_line="10884")
  # After:
  self.settings = Settings(..., call=CallBotConfig(sip_line="10884"))
  ```
- Line 495 (sip_line=None test):
  ```python
  holder.settings = Settings(..., call=CallBotConfig(sip_line=None))
  ```

### D10. `tests/services/test_call_poller.py`
- No import change (uses `MagicMock()` for settings, not real `Settings`)
- MagicMock field access: current code sets `settings.owner_group_id = None`, `settings.error_topic_id = None`. After change, `notify_error_topic` accesses `settings.call.topic_group_id` and `settings.call.error_topic_id`. MagicMock auto-creates nested attrs, so `settings.call.topic_group_id = None` will work. But for clarity:
  ```python
  settings = MagicMock()
  settings.call.topic_group_id = None
  settings.call.error_topic_id = None
  ```

### D11. `tests/features/topic/test_handlers.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field access: `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id`

### D12. `tests/features/topic/test_provide_menu.py`
- No import change (doesn't import Settings directly)
- Update `settings.owner_group_id` → `settings.call.topic_group_id` on the MagicMock/Settings fixture (need to check exact code)

### D13. `tests/test_integration_smoke.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field access: `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id`

### D14. `tests/scenarios/test_topic_flow.py`
- Import: `from call_bot.config import Settings, get_settings` → `from libs.config import Settings, get_settings`
- Field access: `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id`

### D15. `tests/features/topic/handlers/test_managers.py`
- Import: `from call_bot.config import get_settings` → `from libs.config import get_settings`
- Field access: `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id`

### D16. `tests/test_main.py`
- Import (if present): `from call_bot.config import get_settings` → `from libs.config import get_settings`

---

## Task E: Delete `call_bot/config.py`

Remove file after all imports are updated.

---

## Task F: Update rules

### F1. `.claude/rules/project-structure.md`
- Remove `call_bot/config.py` line
- Add under `libs/`:
  ```
  config.py                        # Settings(BaseSettings) + CallBotConfig — env_nested_delimiter="__"
  ```

### F2. `.claude/rules/main.md`
- Update `get_settings()` reference if it mentions `call_bot.config`

### F3. `.claude/rules/development-plan.md`
- Mark Phase 40 complete, advance to Phase 41

---

## Execution order

1. **Task A** — create `libs/config.py`
2. **Task B** — update `.env.test`
3. **Tasks C+D** simultaneously — update all source + test imports and field accesses
4. **Task E** — delete `call_bot/config.py`
5. Run `/lint` → `/test` → fix
6. **Task F** — update rules
7. `/test-quality` → `/audit` → `/commit` → `/progress`

---

## Risk analysis

| Risk | Mitigation |
|---|---|
| `env_nested_delimiter` breaks existing env parsing | Top-level vars (BOT_TOKEN, etc.) have no `__` — unaffected. Only `CALL__*` vars use nesting |
| conftest `load_dotenv(.env.test)` sets old var names | Update `.env.test` BEFORE switching imports. Old flat vars become noise (Settings has `extra="ignore"`) |
| `MagicMock` settings in tests don't auto-create nested `.call.*` | MagicMock auto-creates attrs on access — `settings.call.topic_group_id` creates the chain automatically |
| `CallBotConfig()` default in Settings — env vars not picked up | Pydantic-settings with `env_nested_delimiter` handles this: `CALL__*` env vars populate `CallBotConfig` fields correctly even with `CallBotConfig()` default |
| Tests with `_env_file=None` still read from process env | conftest `load_dotenv(.env.test)` populates process env. After updating `.env.test`, new `CALL__*` vars are set correctly. Old flat vars are ignored (`extra="ignore"`) |

---

## Rules to update after implementation

| File | Change |
|---|---|
| `.claude/rules/project-structure.md` | Add `libs/config.py`, remove `call_bot/config.py` |
| `.claude/rules/main.md` | Update Settings import path reference |
| `.claude/rules/development-plan.md` | Mark Phase 40 done, set current to Phase 41 |

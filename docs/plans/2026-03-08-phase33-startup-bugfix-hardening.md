# Phase 33: Startup Bug Fix + Redis Retry + Production Hardening

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Fix 8 production bugs and hardening issues (task 1 already done in Phase 31).

**Architecture:** Point fixes only (1-5 lines each). No new modules, no new patterns. Minimal cycle: /lint → /test → /commit.

**Tech Stack:** redis-py (Retry, ExponentialBackoff), hmac, Pydantic model_validator, re, structlog.

---

### Task 2: Redis retry on ConnectionPool

**Files:**
- Modify: `call_bot/providers/storage.py:21-24`
- Test: `tests/test_main.py` (add to `TestStorageDestiny`)

**Step 1: Add retry config to `RedisStorage.from_url()`**

```python
# call_bot/providers/storage.py
from redis.backoff import ExponentialBackoff
from redis.retry import Retry

# inside storage() method, change from_url call:
storage = RedisStorage.from_url(
    settings.redis_url,
    key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
    connection_kwargs={
        "retry": Retry(ExponentialBackoff(), 2),
        "retry_on_timeout": True,
    },
)
```

**Step 2: Add test verifying retry is configured**

```python
# tests/test_main.py — add to TestStorageDestiny
def test_storage_has_retry_config(self) -> None:
    """StorageProvider must configure Redis retry."""
    from redis.retry import Retry

    from call_bot.config import get_settings
    from call_bot.providers.storage import StorageProvider

    provider = StorageProvider()
    # Verify the provider code imports and uses Retry
    import inspect
    source = inspect.getsource(provider.storage)
    assert "Retry" in source
    assert "retry_on_timeout" in source
```

**Step 3: Run tests**

Run: `pytest tests/test_main.py::TestStorageDestiny -v`
Expected: PASS

---

### Task 3: Webhook secret timing-safe comparison

**Files:**
- Modify: `call_bot/webhook/unitalk.py:18-19`

**Step 1: Replace `!=` with `hmac.compare_digest()`**

```python
# call_bot/webhook/unitalk.py — add import at top:
import hmac

# line 19, change:
#   if secret != request.app["webhook_secret"]:
# to:
    if not hmac.compare_digest(secret, request.app["webhook_secret"]):
```

**Step 2: Run existing webhook tests**

Run: `pytest tests/webhook/ -v`
Expected: PASS (existing tests cover both valid and invalid secrets)

---

### Task 4: CSV file size check before download

**Files:**
- Modify: `call_bot/features/topic/handlers/upload.py:39-71`
- Modify: `call_bot/features/topic/templates/upload.py` (add `file_too_large()`)
- Test: `tests/features/topic/test_upload.py` (new file)

**Step 1: Add `file_too_large()` template**

```python
# call_bot/features/topic/templates/upload.py — add method to UploadTemplates:
    @staticmethod
    def file_too_large() -> str:
        return _t(
            ru="⚠️ Файл слишком большой (максимум 1 МБ)",
            uz="⚠️ Fayl juda katta (maksimum 1 MB)",
        )
```

**Step 2: Add size check in `on_csv_received` before download**

Insert after `tracker = FSMMessageTracker(state)` (line 50), before the `.csv` extension check:

```python
    # Check file size before download (max 1 MB)
    if message.document.file_size and message.document.file_size > 1_048_576:
        await tracker.track(message.message_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            UploadTemplates.file_too_large(),
            message_thread_id=message.message_thread_id,
        )
        return
```

**Step 3: Add tests**

```python
# tests/features/topic/test_upload.py
from call_bot.features.topic.templates import UploadTemplates


class TestUploadTemplates:
    def test_file_too_large_ru(self) -> None:
        text = UploadTemplates.file_too_large()
        assert "1 МБ" in text or "1 MB" in text

    def test_file_too_large_is_string(self) -> None:
        assert isinstance(UploadTemplates.file_too_large(), str)
```

**Step 4: Run tests**

Run: `pytest tests/features/topic/test_upload.py -v`
Expected: PASS

---

### Task 5: AWS config field names match .env vars

**Files:**
- Modify: `call_bot/config.py:58-61`
- Modify: `call_bot/providers/ocr.py:22-24`

**Step 1: Rename fields in Settings**

```python
# call_bot/config.py — replace:
#   aws_access_key_id: str = ""
#   aws_secret_access_key: str = ""
#   aws_region: str = "us-east-1"
# with:
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = "us-east-1"
```

**Step 2: Update OcrProvider references**

```python
# call_bot/providers/ocr.py:22-24 — change:
        client = boto3.client(
            "textract",
            aws_access_key_id=settings.aws_textract_access_key_id,
            aws_secret_access_key=settings.aws_textract_secret_access_key,
            region_name=settings.aws_textract_region_name,
        )
```

**Step 3: Run tests**

Run: `pytest tests/test_config.py -v`
Expected: PASS

---

### Task 6: Prod config validation (non-empty required fields when debug=False)

**Files:**
- Modify: `call_bot/config.py` (add `@model_validator(mode="after")`)
- Test: `tests/test_config.py` (add tests)

**Step 1: Add model validator**

```python
# call_bot/config.py — add imports:
from typing import Self
from pydantic import model_validator

# Add method to Settings class, after all fields:
    @model_validator(mode="after")
    def _check_prod_required(self) -> Self:
        if self.debug:
            return self
        required = {
            "redis_url": self.redis_url,
            "unitalk_api_token": self.unitalk_api_token,
            "unitalk_webhook_secret": self.unitalk_webhook_secret,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            msg = f"Required in production (debug=False): {', '.join(missing)}"
            raise ValueError(msg)
        return self
```

**Step 2: Add tests**

```python
# tests/test_config.py — add class:
class TestProdConfigValidation:
    def test_prod_rejects_empty_redis_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DEBUG="false")
        monkeypatch.delenv("REDIS_URL", raising=False)
        with pytest.raises(ValidationError, match="redis_url"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_unitalk_token(self, monkeypatch: pytest.MonkeyPatch) -> None:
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
```

**Step 3: Run tests**

Run: `pytest tests/test_config.py -v`
Expected: PASS

---

### Task 7: Resilient shutdown in main.py

**Files:**
- Modify: `main.py:102-108`

**Step 1: Wrap each shutdown step in try/except**

```python
    try:
        await dp.start_polling(bot)
    finally:
        for coro, label in [
            (container.close(), "container_close"),
            (webhook_runner.cleanup(), "webhook_cleanup"),
            (bot.session.close(), "bot_session_close"),
        ]:
            try:
                await coro
            except Exception:
                logger.exception("shutdown_error", step=label)
        logger.info("bot_stopping")
```

**Step 2: Run existing main tests**

Run: `pytest tests/test_main.py -v`
Expected: PASS

---

### Task 8: Remove /health endpoint

**Files:**
- Modify: `call_bot/webhook/server.py:15-16,34`

**Step 1: Delete `_health` handler and route**

Remove:
```python
async def _health(_request: web.Request) -> web.Response:
    return web.Response(text="ok")
```

Remove from `create_webhook_app()`:
```python
    app.router.add_get("/health", _health)
```

**Step 2: Run webhook tests**

Run: `pytest tests/webhook/ -v`
Expected: PASS

---

### Task 9: Pseudonym regex validation

**Files:**
- Modify: `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py`
- Modify: `call_bot/features/topic/templates/get_pseudonym.py` (update error message)
- Test: `tests/features/topic/test_add_trainee_get_pseudonym.py` (add regex tests)

**Step 1: Add regex check in handler**

```python
# call_bot/features/topic/handlers/add_trainee/get_pseudonym.py — add import:
import re

# Add pattern constant after _MAX_LENGTH:
_PATTERN = re.compile(r"^[a-zA-Zа-яА-ЯёЁ0-9\s\-]{3,50}$")

# Replace the length check in on_pseudonym_entered:
#   if len(text) < _MIN_LENGTH or len(text) > _MAX_LENGTH:
# with:
        if not _PATTERN.fullmatch(text):
```

Note: `_MIN_LENGTH` and `_MAX_LENGTH` constants stay (used in tests and template text). The regex `{3,50}` enforces both length and character set in one check.

**Step 2: Update template error message**

```python
# call_bot/features/topic/templates/get_pseudonym.py — update invalid_pseudonym():
    @staticmethod
    def invalid_pseudonym() -> str:
        return _t(
            ru="⚠️ Псевдоним: 3-50 символов, только буквы, цифры, пробелы и дефис",
            uz="⚠️ Taxallus: 3-50 belgi, faqat harflar, raqamlar, bo'sh joy va tire",
        )
```

**Step 3: Add regex tests**

```python
# tests/features/topic/test_add_trainee_get_pseudonym.py — add:
import re

from call_bot.features.topic.handlers.add_trainee.get_pseudonym import _PATTERN


class TestPseudonymRegex:
    def test_accepts_latin(self) -> None:
        assert _PATTERN.fullmatch("John Doe")

    def test_accepts_cyrillic(self) -> None:
        assert _PATTERN.fullmatch("Иван Иванов")

    def test_accepts_digits(self) -> None:
        assert _PATTERN.fullmatch("User123")

    def test_accepts_hyphen(self) -> None:
        assert _PATTERN.fullmatch("Anna-Maria")

    def test_rejects_emoji(self) -> None:
        assert not _PATTERN.fullmatch("Hello 😀")

    def test_rejects_special_chars(self) -> None:
        assert not _PATTERN.fullmatch("user@name")

    def test_rejects_too_short(self) -> None:
        assert not _PATTERN.fullmatch("AB")

    def test_rejects_too_long(self) -> None:
        assert not _PATTERN.fullmatch("A" * 51)

    def test_rejects_rtl_override(self) -> None:
        assert not _PATTERN.fullmatch("test\u202eevil")
```

**Step 4: Run tests**

Run: `pytest tests/features/topic/test_add_trainee_get_pseudonym.py -v`
Expected: PASS

---

### Execution Order

Tasks 2-9 are independent. Execute in order, then run full test suite:

```bash
pytest --tb=short -q
```

After all tasks pass: `/lint` → `/test` → `/commit`

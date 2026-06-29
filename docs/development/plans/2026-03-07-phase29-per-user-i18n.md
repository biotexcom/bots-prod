# Phase 29: Per-user i18n via Telegram language_code

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Show texts in user's language (ru/uz) automatically via `language_code` from Telegram, instead of global `bot_lang` setting.

**Architecture:** Replace `get_settings().bot_lang` in `_t()` with a `ContextVar[str]` (default `"ru"`). A global `LangMiddleware` reads `event.from_user.language_code` on every update and sets the ContextVar. Move `i18n.py` from `call_bot/` to `libs/` (shared utility). Remove `bot_lang` from Settings.

**Tech Stack:** Python 3.13+, contextvars, aiogram BaseMiddleware, structlog, pytest

---

## Summary of changes

| Area | What changes |
|------|-------------|
| `libs/i18n.py` | New file: `_lang_var` ContextVar + `_t()` reads from it |
| `call_bot/i18n.py` | Deleted (replaced by `libs/i18n.py`) |
| `call_bot/features/trainee/templates.py` | Import: `call_bot.i18n` -> `libs.i18n` |
| `call_bot/config.py` | Remove `bot_lang` field |
| `call_bot/middleware/lang.py` | New: LangMiddleware sets ContextVar per request |
| `call_bot/middleware/__init__.py` | Add LangMiddleware to `get_global_middleware()` |
| 5 test files | Replace `patch("call_bot.i18n.get_settings")` with `_lang_var.set()` |

---

### Task 1: Create `libs/i18n.py` with ContextVar

**Files:**
- Create: `libs/i18n.py`
- Test: `tests/test_i18n.py` (rewrite)

**Step 1: Write `libs/i18n.py`**

```python
"""Bilingual i18n helpers with per-request language via ContextVar."""

from contextvars import ContextVar

_lang_var: ContextVar[str] = ContextVar("lang", default="ru")


def _t(ru: str, uz: str) -> str:
    """Pick language by current ContextVar value."""
    return ru if _lang_var.get() == "ru" else uz


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    """Russian pluralization: 1 kontakt, 2 kontakta, 5 kontaktov."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return few
    return many


def _plural_uz(n: int, one: str, other: str) -> str:
    """Uzbek pluralization: 1 kontakt, 2 kontaktlar."""
    return one if n == 1 else other
```

**Step 2: Rewrite `tests/test_i18n.py`**

Replace all `patch("call_bot.i18n.get_settings")` with `_lang_var.set()`:

```python
"""Tests for i18n helpers."""

import pytest

from libs.i18n import _lang_var, _plural_ru, _plural_uz, _t


class TestT:
    def test_returns_ru_when_lang_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert _t(ru="Privet", uz="Salom") == "Privet"
        finally:
            _lang_var.reset(token)

    def test_returns_uz_when_lang_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _t(ru="Privet", uz="Salom") == "Salom"
        finally:
            _lang_var.reset(token)

    def test_returns_uz_for_unknown_lang(self) -> None:
        token = _lang_var.set("en")
        try:
            assert _t(ru="Privet", uz="Salom") == "Salom"
        finally:
            _lang_var.reset(token)

    def test_default_is_ru(self) -> None:
        # ContextVar default is "ru" — no set() needed
        assert _t(ru="Privet", uz="Salom") == "Privet"


class TestPluralRu:
    @pytest.mark.parametrize(
        ("n", "expected"),
        [
            (1, "kontakt"),
            (2, "kontakta"),
            (5, "kontaktov"),
            (11, "kontaktov"),
            (21, "kontakt"),
            (22, "kontakta"),
            (25, "kontaktov"),
            (111, "kontaktov"),
            (121, "kontakt"),
        ],
    )
    def test_plural_forms(self, n: int, expected: str) -> None:
        result = _plural_ru(n, one="kontakt", few="kontakta", many="kontaktov")
        assert result == expected


class TestPluralUz:
    def test_one(self) -> None:
        assert _plural_uz(1, one="kontakt", other="kontaktlar") == "kontakt"

    def test_other(self) -> None:
        assert _plural_uz(2, one="kontakt", other="kontaktlar") == "kontaktlar"

    def test_zero(self) -> None:
        assert _plural_uz(0, one="kontakt", other="kontaktlar") == "kontaktlar"
```

**Step 3: Run tests**

Run: `pytest tests/test_i18n.py -v`
Expected: ALL PASS

**Step 4: Delete `call_bot/i18n.py`**

Run: `rm call_bot/i18n.py`

**Step 5: Commit**

```bash
git add libs/i18n.py tests/test_i18n.py
git rm call_bot/i18n.py
git commit -m "refactor: move i18n to libs/, replace bot_lang with ContextVar"
```

---

### Task 2: Update imports in source and test files

**Files:**
- Modify: `call_bot/features/trainee/templates.py:6` (import)
- Modify: `tests/templates/test_bot_description.py` (rewrite patches)
- Modify: `tests/features/manager/test_templates.py` (rewrite patches)
- Modify: `tests/features/manager/test_templates_hypothesis.py` (rewrite patches)

**Step 1: Update `call_bot/features/trainee/templates.py`**

Line 6: change `from call_bot.i18n import _t` to:
```python
from libs.i18n import _t
```

**Step 2: Rewrite `tests/templates/test_bot_description.py`**

Replace `patch("call_bot.i18n.get_settings")` with `_lang_var.set()`:

```python
"""Tests for bot description lifecycle templates."""

import dataclasses

import pytest

from libs.bot_info import BotDescriptionTemplates
from libs.i18n import _lang_var


class TestBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(BotDescriptionTemplates)
        assert BotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_bot_description_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)

    def test_bot_description_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)

    def test_bot_name(self) -> None:
        result = BotDescriptionTemplates.bot_name()
        assert result == "Call Bot"

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_short_description(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BotDescriptionTemplates.short_description()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0
```

**Step 3: Rewrite `tests/features/manager/test_templates.py`**

Replace all `settings = type("S", (), {"bot_lang": lang})()` + `patch(...)` with `_lang_var.set()`:

```python
"""Tests for trainee feature templates."""

import pytest

from call_bot.features.trainee.templates import ManagerTemplates
from libs.i18n import _lang_var


class TestManagerTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_no_access(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.no_access()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_deactivated(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.deactivated()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_text_only(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.text_only()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_header(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.batch_header(count=10, processed=3)
        finally:
            _lang_var.reset(token)
        assert "3" in result
        assert "10" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_empty(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.batch_empty()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_minimal(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.contact_card(
                phone="+998901234567",
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
        finally:
            _lang_var.reset(token)
        assert "+998901234567" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_full(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.contact_card(
                phone="+998901234567",
                name="Anna",
                city="Tashkent",
                age=28,
                height=165,
                weight=55,
                children_count=2,
                cesarean_count="1",
                blood_type="II+",
            )
        finally:
            _lang_var.reset(token)
        assert "+998901234567" in result
        assert "Anna" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_initiated(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.call_initiated()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_error_no_sip(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.call_error_no_sip()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_help_instruction(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.help_instruction()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "/start" in result


class TestStatusIcon:
    def test_none_returns_white_square(self) -> None:
        assert ManagerTemplates.status_icon(None) == "\u2b1c"

    def test_answer_returns_check(self) -> None:
        assert ManagerTemplates.status_icon("ANSWER") == "\u2705"

    def test_busy_retry_0_returns_retry(self) -> None:
        assert ManagerTemplates.status_icon("BUSY", retry_count=0) == "\U0001f504"

    def test_noanswer_retry_0_returns_retry(self) -> None:
        assert ManagerTemplates.status_icon("NOANSWER", retry_count=0) == "\U0001f504"

    def test_unknown_returns_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("something_else") == "\U0001f4f5"


class TestCallResultTemplates:
    def test_call_result_reached_with_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=9)
        assert "9" in text

    def test_call_result_reached_zero_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=0)
        assert text  # non-empty

    def test_call_result_busy(self) -> None:
        text = ManagerTemplates.call_result_busy()
        assert text  # non-empty

    def test_call_result_no_answer(self) -> None:
        text = ManagerTemplates.call_result_no_answer()
        assert text  # non-empty

    def test_call_result_fail(self) -> None:
        text = ManagerTemplates.call_result_fail()
        assert text  # non-empty

    def test_call_result_unknown(self) -> None:
        text = ManagerTemplates.call_result_unknown()
        assert text  # non-empty

    def test_call_result_text_answer(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="ANSWER", seconds_talk=9)
        assert "9" in text

    def test_call_result_text_busy(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="BUSY", seconds_talk=0)
        assert text


class TestPhase25Templates:
    """New templates added in Phase 25."""

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_start_blocked(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.start_blocked()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_in_progress(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.call_in_progress()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_not_found(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.contact_not_found()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_understood(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ManagerTemplates.btn_understood()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0


class TestBtnNewBatch:
    def test_returns_string(self) -> None:
        result = ManagerTemplates.btn_new_batch()
        assert isinstance(result, str)
        assert len(result) > 0
```

**Step 4: Rewrite `tests/features/manager/test_templates_hypothesis.py`**

```python
"""Property-based tests for ManagerTemplates."""

from libs.i18n import _lang_var
from hypothesis import given, settings

from call_bot.features.trainee.templates import ManagerTemplates
from tests.strategies import (
    ages,
    blood_types,
    cesarean_counts,
    children_counts,
    cities,
    heights,
    names,
    phones,
    weights,
)


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        token = _lang_var.set("ru")
        try:
            result = ManagerTemplates.contact_card(
                phone=phone,
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert phone in result
        finally:
            _lang_var.reset(token)

    @given(
        phone=phones,
        name=names,
        city=cities,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        cesarean_count=cesarean_counts,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_card_never_crashes(
        self,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> None:
        token = _lang_var.set("ru")
        try:
            result = ManagerTemplates.contact_card(
                phone=phone,
                name=name,
                city=city,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type,
            )
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)
```

**Step 5: Run all tests**

Run: `pytest tests/test_i18n.py tests/templates/test_bot_description.py tests/features/manager/test_templates.py tests/features/manager/test_templates_hypothesis.py -v`
Expected: ALL PASS

**Step 6: Commit**

```bash
git add -A
git commit -m "refactor: update all i18n imports and tests to use libs.i18n ContextVar"
```

---

### Task 3: Remove `bot_lang` from Settings

**Files:**
- Modify: `call_bot/config.py:26` (delete `bot_lang` line)
- Modify: `tests/test_config.py:70-79` (delete 2 tests)

**Step 1: Remove `bot_lang` from `call_bot/config.py`**

Delete line 26: `bot_lang: str = "ru"`

**Step 2: Remove bot_lang tests from `tests/test_config.py`**

Delete `test_bot_lang_defaults_to_ru` (lines 70-74) and `test_bot_lang_from_env` (lines 76-79).

**Step 3: Run config tests**

Run: `pytest tests/test_config.py -v`
Expected: ALL PASS

**Step 4: Grep for remaining `bot_lang` references in source**

Run: `grep -r "bot_lang" call_bot/ libs/ tests/ --include="*.py"`
Expected: no matches (only docs/plans may have historical references)

**Step 5: Commit**

```bash
git add -A
git commit -m "refactor: remove bot_lang from Settings (replaced by per-user ContextVar)"
```

---

### Task 4: Create LangMiddleware

**Files:**
- Create: `call_bot/middleware/lang.py`
- Modify: `call_bot/middleware/__init__.py` (add to list)
- Test: `tests/middleware/test_lang.py` (new)

**Step 1: Write `call_bot/middleware/lang.py`**

```python
"""Language middleware -- sets per-user language from Telegram language_code."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


class LangMiddleware(BaseMiddleware):
    """Set i18n language ContextVar from user's Telegram language_code."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        code = getattr(user, "language_code", None) or ""
        lang = "uz" if code.startswith("uz") else "ru"
        token = _lang_var.set(lang)
        try:
            return await handler(event, data)
        finally:
            _lang_var.reset(token)
```

Pattern follows `LoggingContextMiddleware`: uses `data.get("event_from_user")` (aiogram extracts this from any update type). Defaults to `"ru"` when no user or no `language_code`.

**Step 2: Add to `get_global_middleware()` in `call_bot/middleware/__init__.py`**

```python
"""Global middleware -- explicit ordered list."""

from aiogram import BaseMiddleware

from call_bot.middleware.error_handler import TelegramErrorMiddleware
from call_bot.middleware.lang import LangMiddleware
from call_bot.middleware.logging_context import LoggingContextMiddleware


def get_global_middleware() -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
```

Order: error handler (outermost) -> logging context -> lang (innermost). Lang runs closest to handler so language is set for all downstream code.

**Step 3: Write tests `tests/middleware/test_lang.py`**

```python
"""Tests for LangMiddleware."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from call_bot.middleware.lang import LangMiddleware
from libs.i18n import _lang_var, _t


@pytest.fixture
def middleware() -> LangMiddleware:
    return LangMiddleware()


def _make_data(language_code: str | None) -> dict:
    """Build middleware data dict with a fake user."""
    if language_code is None:
        return {}
    user = MagicMock()
    user.language_code = language_code
    return {"event_from_user": user}


class TestLangMiddleware:
    @pytest.mark.asyncio
    async def test_uz_language_code_sets_uz(self, middleware: LangMiddleware) -> None:
        handler = AsyncMock(return_value=None)
        event = MagicMock()

        async def _capture_handler(ev, data):
            assert _lang_var.get() == "uz"
            return None

        await middleware(_capture_handler, event, _make_data("uz"))

    @pytest.mark.asyncio
    async def test_uz_UZ_language_code_sets_uz(self, middleware: LangMiddleware) -> None:
        """language_code 'uz-UZ' should also resolve to uz."""

        async def _capture_handler(ev, data):
            assert _lang_var.get() == "uz"

        await middleware(_capture_handler, MagicMock(), _make_data("uz-UZ"))

    @pytest.mark.asyncio
    async def test_ru_language_code_sets_ru(self, middleware: LangMiddleware) -> None:
        async def _capture_handler(ev, data):
            assert _lang_var.get() == "ru"

        await middleware(_capture_handler, MagicMock(), _make_data("ru"))

    @pytest.mark.asyncio
    async def test_en_language_code_defaults_to_ru(self, middleware: LangMiddleware) -> None:
        async def _capture_handler(ev, data):
            assert _lang_var.get() == "ru"

        await middleware(_capture_handler, MagicMock(), _make_data("en"))

    @pytest.mark.asyncio
    async def test_no_user_defaults_to_ru(self, middleware: LangMiddleware) -> None:
        async def _capture_handler(ev, data):
            assert _lang_var.get() == "ru"

        await middleware(_capture_handler, MagicMock(), {})

    @pytest.mark.asyncio
    async def test_none_language_code_defaults_to_ru(self, middleware: LangMiddleware) -> None:
        user = MagicMock()
        user.language_code = None

        async def _capture_handler(ev, data):
            assert _lang_var.get() == "ru"

        await middleware(_capture_handler, MagicMock(), {"event_from_user": user})

    @pytest.mark.asyncio
    async def test_contextvar_reset_after_handler(self, middleware: LangMiddleware) -> None:
        """ContextVar must be reset after handler completes."""
        original = _lang_var.get()

        await middleware(AsyncMock(), MagicMock(), _make_data("uz"))

        assert _lang_var.get() == original

    @pytest.mark.asyncio
    async def test_contextvar_reset_on_handler_error(self, middleware: LangMiddleware) -> None:
        """ContextVar must be reset even if handler raises."""
        original = _lang_var.get()

        async def _failing_handler(ev, data):
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            await middleware(_failing_handler, MagicMock(), _make_data("uz"))

        assert _lang_var.get() == original

    @pytest.mark.asyncio
    async def test_t_returns_uz_inside_handler(self, middleware: LangMiddleware) -> None:
        """End-to-end: _t() returns Uzbek text inside middleware with uz user."""

        async def _capture_handler(ev, data):
            assert _t(ru="Privet", uz="Salom") == "Salom"

        await middleware(_capture_handler, MagicMock(), _make_data("uz"))
```

**Step 4: Run middleware tests**

Run: `pytest tests/middleware/test_lang.py -v`
Expected: ALL PASS

**Step 5: Run full test suite**

Run: `pytest -x`
Expected: ALL PASS

**Step 6: Commit**

```bash
git add -A
git commit -m "feat: add LangMiddleware for per-user i18n via Telegram language_code"
```

---

### Task 5: Update rules and docs

**Files:**
- Modify: `.claude/rules/project-structure.md` (move i18n, add middleware/lang.py)
- Modify: `.claude/rules/middleware.md` (document LangMiddleware)
- Modify: `.claude/rules/templates.md` (language determined per-user)
- Modify: `.claude/rules/development-plan.md` (mark Phase 29 done)

**Step 1: Update `project-structure.md`**

- Under `libs/`: add `i18n.py` with description `_t(ru, uz), _plural_ru(), _plural_uz() — ContextVar-based per-user language`
- Remove `call_bot/i18n.py` line
- Under `call_bot/middleware/`: add `lang.py` with description `LangMiddleware — sets language ContextVar from Telegram language_code`

**Step 2: Update `middleware.md`**

Add LangMiddleware to the documented middleware list. Note: registered via `get_global_middleware()` on `dp.update.outer_middleware()`. Reads `data["event_from_user"].language_code`. Sets `_lang_var` ContextVar from `libs.i18n`.

**Step 3: Update `templates.md`**

Rule 4: change description from "global `bot_lang` setting" to "per-user via `ContextVar` set by `LangMiddleware`". `_t()` reads language from `_lang_var` ContextVar (default `"ru"`).

**Step 4: Update `development-plan.md`**

Move Phase 29 to completed. Remove draft content.

**Step 5: Commit**

```bash
git add -A
git commit -m "docs: update rules for Phase 29 per-user i18n"
```

---

## Post-work checklist

After all tasks:
1. `/lint` -- ruff + mypy + PyCharm diagnostics, fix all
2. `/test` -- run full suite, fix failures
3. `/test-quality` -- hypothesis + manual mutation analysis
4. `/audit` -- complexity, dead code, security, typing
5. `/commit` -- final commit
6. `/progress` -- update PROGRESS.md

## Edge cases and design notes

- **Startup context (no user):** `setup_bot_info()` runs at startup. `_lang_var` has default `"ru"`, so bot profile is always Russian. Correct behavior.
- **Topic templates (Russian-only):** `TopicTemplates` in `features/topic/templates.py` does NOT use `_t()` -- all Russian. Not affected.
- **Webhook handler:** `handle_call_end()` in `webhook/unitalk.py` has no Telegram user context. Any `_t()` calls there would use default `"ru"`. Currently no `_t()` in webhook code.
- **Background `bg.update()`:** Triggers dialog redraw in user's context -- aiogram propagates ContextVars in the callback, so middleware sets lang before getter runs.
- **pytest-xdist:** ContextVar is per-coroutine, not per-thread. Each test gets its own ContextVar state via `token`/`reset`. No xdist_group needed.

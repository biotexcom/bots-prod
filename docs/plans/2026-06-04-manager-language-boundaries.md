# Manager UI Language — Three Transport Boundaries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Execute in MAIN CONTEXT, one task at a time (subagents forbidden per `.claude/rules/development-plan.md`).

**Goal:** An Uzbek-language manager sees Uzbek text everywhere in the обзвон surface, with no Russian→Uzbek flip, by setting the single `_lang_var` ContextVar correctly at each of the three transport boundaries and removing the per-render `call_state.lang` overrides.

**Architecture:** `_lang_var` (`libs/i18n.py`, default `"ru"`) stays the single source of truth. A new shared `detect_lang(code)` helper resolves a Telegram `language_code` to `"ru" | "uz"` identically at every boundary: Telegram updates → `LangMiddleware` (already wired), webapp → `get_telegram_user` (the shared `Depends` of all webapp routes), Unitalk webhook → `webhook_card_renderer` (unchanged — `call_state.lang` is its legitimate language source). The three per-render overrides that painted stale `call_state.lang` (default `"ru"` before the first call) are removed.

**Tech Stack:** Python 3.13, aiogram 3.x middleware, FastAPI + Dishka `Depends()` escape-hatch, `contextvars.ContextVar`, pytest-asyncio, fakeredis, MockTelegramBot E2E harness.

---

## Read before executing — Skill audit trail (MANDATORY)

Read these in MAIN CONTEXT before/while executing. Audit trail per `.claude/rules/development-plan.md`:

**Skills READ (relevant):**
- `python-idioms` — Task 1 writes `detect_lang` (prefix-match helper: `frozenset`, guard clause, `str.startswith`) and simplifies `LangMiddleware`; idiomatic style + truthiness (`code or ""`) matters.
- `async-python-patterns` — the fix's correctness rests on ContextVar semantics: `asyncio.create_task()` and `asyncio.to_thread()` COPY the current context, so a `_lang_var` set at the boundary is inherited by every `fire_and_forget_*` render task; each request runs in its own task context, so no `reset` is needed. The skill confirms both facts (§ "contextvars Across Tasks").
- `fastapi-patterns` — Task 4 modifies `get_telegram_user`, a `Depends()` escape-hatch dependency (Pattern 2: resolve `Settings` from `request.state.dishka_container`); confirms the dependency runs in the same request task as the endpoint.
- `python-testing-strategies` — boundary test (mock `Request`), E2E via `MockTelegramBot`/`e2e_bot` harness, `AsyncMock`, factory/fixtures, mock parity rule.
- `test-quality` — drift-lock source-grep + `detect_lang` edge-case parametrization (boundary inputs `"uz"/"uz-UZ"/"ru"/"en"/None/""`); ensures tests catch the real regression, not "green for show".

**Skills SKIPPED (proof):**
- `python-design-patterns` — no new class hierarchy/abstraction; one pure function + one middleware simplification.
- `python-performance` — no data-structure / hot-loop / caching change; `frozenset` membership is trivial.
- `postgres-patterns` — File map has zero SQL / migration / DB-query changes.
- `python-layered-architecture` — placement is obvious (shared helper beside `_lang_var` in `libs/i18n.py`); no layer-boundary change.
- `error-handling-patterns` — no new `except` / retry; `auth.py` error handling is unchanged (only a `_lang_var.set` added after the existing happy-path validation).
- `docker-patterns` / `docker-networking-images` — no Dockerfile / compose / networking touched.
- `redis-patterns` — `call_state.lang` (Redis) is KEPT and untouched; no Redis code change. The E2E reuses the existing fakeredis fixture.
- `telegram-features` — the `LangMiddleware` change is a behaviour-preserving internal refactor; no new handler / keyboard / `callback_data` / update-type / middleware-ordering.
- `structured-logging` — only existing debug logs (`lang_detected` kept; `webapp_auth_ok` gains a `lang=` field); no new behavioural event, no config / contextvar-binding change.

**Also read before executing:** `CLAUDE.md`, `.claude/rules/development-plan.md` (END TO END), `.claude/rules/templates.md` (bilingual `_t` rule), `.claude/rules/testing.md` (mock-parity + E2E `pytestmark`), and the design `docs/plans/2026-06-04-manager-language-boundaries-design.md`.

---

## File Structure

| File | Responsibility | Change |
|---|---|---|
| `libs/i18n.py` | i18n core: `_lang_var` + `_t` + the language-resolution rule | **add** `detect_lang(code)` + `_SUPPORTED_LANGS` / `_DEFAULT_LANG` |
| `libs/middleware/dispatcher/lang.py` | Telegram-update language boundary | use `detect_lang`; drop now-vestigial `supported`/`default` ctor params |
| `call_bot/api/routes/webapp/auth.py` | Webapp language boundary (shared `Depends`) | `get_telegram_user` sets `_lang_var = detect_lang(user.language_code)` |
| `call_bot/services/tab_render_coordinator.py` | Tab-switch render | **remove** `_lang_var.set(call_state.lang)` (+ unused import) |
| `call_bot/features/trainee/handlers/card.py` | Card refresh render | **remove** `_lang_var.set(call_state.lang)` (+ unused import) |
| `call_bot/api/routes/webapp/form.py` | Webapp form-save re-render | **remove** `_lang_var.set(call_state.lang)` in `_try_rerender_card` (+ unused import) |
| `call_bot/api/routes/webapp/contact.py` | Webapp add-contact main re-render | **comment only** (language already from the `Depends`) |
| `call_bot/services/webhook_card_renderer.py` | Unitalk webhook render boundary | **NO change** (legitimate `call_state.lang` boundary) |
| `tests/mock_server/updates.py` | `UpdateBuilder` (mock parity) | thread `language_code` param into `_make_user` |
| `tests/mock_server/client.py` | `MockTelegramBot` (mock parity) | thread `language_code` into `UpdateBuilder` |
| `tests/mock_server/e2e_harness.py` | `build_e2e_bot` (mock parity) | thread `language_code` into `MockTelegramBot` |
| tests | unit / boundary / drift-lock / E2E regression | new + extended |

Verified facts that the plan relies on (do not re-derive):
- `ContactState.lang` defaults to `"ru"` (`call_bot/models/call_state.py:25`); `RedisCallState.get_state` returns `ContactState()` (lang `"ru"`) for a not-yet-called contact (`redis_call_state.py:178`). → `data.call_state.lang == "ru"` before the first call. This is the bug trigger.
- Card header constants: `_CARD_HEADER_RU = "📋 Карточка контакта"`, `_CARD_HEADER_UZ = "📋 Kontakt kartasi"` (`contact_card.py:14-15`).
- `_card_open_block` (`tab_render_coordinator.py:249-264`) blocks *leaving* обзвон with a card open, so the tab-switch→`_fetch_card` state is NOT reachable by buttons alone — the E2E seeds `active_tab="potential"` + `current_contact_id` via the real `RedisTraineeSession` (reachable-by-construction; legitimate test setup, same spirit as a direct repo write).
- The only `LangMiddleware(...)` construction sites are `libs/middleware/__init__.py:41` and `tests/libs/middleware/test_lang.py:14`, both no-arg — so dropping the ctor params is safe.
- `_lang_var` is imported in each override file ONLY for the override line (form.py:30, card.py:25, tab_render_coordinator.py:39) — so each import is removed with its line.

---

### Task 1: `detect_lang` helper in `libs/i18n.py`

**Files:**
- Modify: `libs/i18n.py`
- Test: `tests/libs/test_i18n.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/libs/test_i18n.py` (import `detect_lang` in the existing import block: `from libs.i18n import (..., detect_lang, ...)`):

```python
class TestDetectLang:
    @pytest.mark.parametrize(
        ("code", "expected"),
        [
            ("uz", "uz"),
            ("uz-UZ", "uz"),
            ("uz-Latn", "uz"),
            ("ru", "ru"),
            ("ru-RU", "ru"),
            ("en", "ru"),
            ("", "ru"),
            (None, "ru"),
        ],
    )
    def test_detect_lang(self, code: str | None, expected: str) -> None:
        from libs.i18n import detect_lang

        assert detect_lang(code) == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/test_i18n.py::TestDetectLang -v`
Expected: FAIL with `ImportError: cannot import name 'detect_lang'`.

- [ ] **Step 3: Write minimal implementation**

In `libs/i18n.py`, add immediately after the `_lang_var` definition (line 5):

```python
_SUPPORTED_LANGS: frozenset[str] = frozenset({"uz"})
_DEFAULT_LANG = "ru"


def detect_lang(code: str | None) -> str:
    """Resolve a Telegram ``language_code`` to a supported UI language.

    The single rule used at every transport boundary (Telegram middleware,
    webapp auth dependency): a code starting with a supported tag -> that
    language; everything else -> the default (``ru``).
    """
    prefix = code or ""
    for lang in _SUPPORTED_LANGS:
        if prefix.startswith(lang):
            return lang
    return _DEFAULT_LANG
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/test_i18n.py -v`
Expected: PASS (all `TestDetectLang` cases + the existing i18n tests stay green).

- [ ] **Step 5: Commit**

```bash
git add libs/i18n.py tests/libs/test_i18n.py
git commit -m "feat(i18n): add detect_lang() shared language-resolution helper"
```

---

### Task 2: `LangMiddleware` uses `detect_lang` (behaviour-preserving)

**Files:**
- Modify: `libs/middleware/dispatcher/lang.py`
- Test: `tests/libs/middleware/test_lang.py` (existing — must stay green)

- [ ] **Step 1: Run the existing test as the baseline (must be green now)**

Run: `pytest tests/libs/middleware/test_lang.py -v`
Expected: PASS (8 tests). This is the behaviour-preserving contract the refactor must not break.

- [ ] **Step 2: Refactor the middleware to use `detect_lang`**

Replace the whole body of `libs/middleware/dispatcher/lang.py` with:

```python
"""Language middleware -- sets per-user language from Telegram language_code."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from libs.i18n import _lang_var, detect_lang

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
        code = getattr(user, "language_code", None)
        lang = detect_lang(code)
        user_id = getattr(user, "id", None)
        logger.debug(
            "lang_detected",
            user_id=user_id,
            telegram_lang=code,
            resolved_lang=lang,
        )
        token = _lang_var.set(lang)
        try:
            return await handler(event, data)
        finally:
            _lang_var.reset(token)
```

Note: the `supported`/`default` ctor params and `__slots__`/`__init__` are dropped — both construction sites (`libs/middleware/__init__.py:41`, `tests/libs/middleware/test_lang.py:14`) call `LangMiddleware()` with no args. `BaseMiddleware` needs no custom `__init__`.

- [ ] **Step 3: Run the existing test to verify behaviour preserved**

Run: `pytest tests/libs/middleware/test_lang.py -v`
Expected: PASS (all 8 tests green — `uz`→uz, `uz-UZ`→uz, `ru`→ru, `en`→ru, no-user→ru, `None`→ru, reset-after, reset-on-error).

- [ ] **Step 4: Sanity-check no other caller passed ctor args**

Run: `grep -rn "LangMiddleware(" --include=*.py .`
Expected: only `libs/middleware/__init__.py:41` and `tests/libs/middleware/test_lang.py:14`, both `LangMiddleware()` with no args.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dispatcher/lang.py
git commit -m "refactor(lang-mw): resolve language via shared detect_lang()"
```

---

### Task 3: Mock parity — thread `language_code` through the E2E harness

This is the mock-parity prerequisite for the Task 6 E2E. Per `.claude/rules/testing.md`, a test that needs the simulated user to carry `language_code="uz"` requires `UpdateBuilder` to expose it. Default stays `"ru"` so every existing test is unaffected. (No new Telegram API method/update-type is introduced, so `/mock-sync` is a no-op verification here, not a hard requirement.)

**Files:**
- Modify: `tests/mock_server/updates.py`, `tests/mock_server/client.py`, `tests/mock_server/e2e_harness.py`
- Test: `tests/mock_server/tests/test_updates.py`

- [ ] **Step 1: Write the failing mock-feature test**

Add to `tests/mock_server/tests/test_updates.py`:

```python
def test_update_builder_threads_language_code() -> None:
    from tests.mock_server.updates import UpdateBuilder

    builder = UpdateBuilder(user_id=70_007, language_code="uz")
    update = builder.make_message_update("hi")

    assert update.message is not None
    assert update.message.from_user is not None
    assert update.message.from_user.language_code == "uz"


def test_update_builder_language_code_defaults_to_ru() -> None:
    from tests.mock_server.updates import UpdateBuilder

    update = UpdateBuilder(user_id=70_007).make_message_update("hi")

    assert update.message is not None
    assert update.message.from_user is not None
    assert update.message.from_user.language_code == "ru"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/mock_server/tests/test_updates.py::test_update_builder_threads_language_code -v`
Expected: FAIL with `TypeError: __init__() got an unexpected keyword argument 'language_code'`.

- [ ] **Step 3: Thread the param through `UpdateBuilder`**

In `tests/mock_server/updates.py`, add the parameter to `__init__` and use it in `_make_user`:

```python
    def __init__(
        self,
        user_id: int = 123456789,
        chat_id: int | None = None,
        chat_type: str = "private",
        message_thread_id: int | None = None,
        language_code: str = "ru",
    ) -> None:
        self.user_id = user_id
        self.chat_id = chat_id if chat_id is not None else user_id
        self.chat_type = chat_type
        self.message_thread_id = message_thread_id
        self.language_code = language_code
        self._update_id_counter = 0
        self._message_id_counter = 0
```

```python
    def _make_user(self) -> User:
        """Create test user."""
        return User(
            id=self.user_id,
            is_bot=False,
            first_name="Test",
            last_name="User",
            username="testuser",
            language_code=self.language_code,
        )
```

- [ ] **Step 4: Thread the param through `MockTelegramBot`**

In `tests/mock_server/client.py`, add `language_code: str = "ru"` to `MockTelegramBot.__init__` and pass it into the `UpdateBuilder`:

```python
    def __init__(
        self,
        dispatcher: Dispatcher,
        user_id: int = 123456789,
        chat_id: int | None = None,
        chat_type: str = "private",
        message_thread_id: int | None = None,
        language_code: str = "ru",
    ) -> None:
        self.dispatcher = dispatcher
        self.user_id = user_id
        self.chat_id = chat_id if chat_id is not None else user_id
        self.chat_type = chat_type
        self.message_thread_id = message_thread_id

        self._server = FakeTelegramServer()
        self._test_server: TestServer | None = None
        self._bot: Bot | None = None
        self._update_builder = UpdateBuilder(
            user_id=user_id,
            chat_id=self.chat_id,
            chat_type=chat_type,
            message_thread_id=message_thread_id,
            language_code=language_code,
        )
```

- [ ] **Step 5: Thread the param through `build_e2e_bot`**

In `tests/mock_server/e2e_harness.py`, add the parameter to `build_e2e_bot` and pass it into `MockTelegramBot`:

```python
async def build_e2e_bot(
    test_pool: asyncpg.Pool, settings: Settings, language_code: str = "ru"
) -> AsyncIterator[MockTelegramBot]:
    """Boot a real Dispatcher + Dishka container against MockTelegramBot.

    Caller owns DB migrations + cleanup. Function-scoped — DO NOT promote to
    session (AsyncMock state would leak across tests).
    """
    redis: FakeRedis = FakeRedis(server=FakeServer(), decode_responses=True)
    unitalk_mock = make_unitalk_mock()

    async with MockTelegramBot(
        None,  # type: ignore[arg-type]
        user_id=70_007,
        language_code=language_code,
    ) as mock_bot:
```

(Leave the rest of `build_e2e_bot` unchanged.)

- [ ] **Step 6: Run mock-parity tests + the full mock_server suite to verify nothing regressed**

Run: `pytest tests/mock_server/tests/test_updates.py -v && pytest tests/mock_server/ -q`
Expected: PASS (new tests green; all existing mock_server tests green — default `"ru"` preserves behaviour).

- [ ] **Step 7: Commit**

```bash
git add tests/mock_server/updates.py tests/mock_server/client.py tests/mock_server/e2e_harness.py tests/mock_server/tests/test_updates.py
git commit -m "test(mock): thread language_code through UpdateBuilder/MockTelegramBot/build_e2e_bot"
```

---

### Task 4: Webapp language boundary — `get_telegram_user` sets `_lang_var`

**Files:**
- Modify: `call_bot/api/routes/webapp/auth.py`
- Test: `tests/call_bot/api/webapp/test_auth.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/call_bot/api/webapp/test_auth.py` (the existing `_make_init_data(bot_token, user=None, **extra)` helper is reused):

```python
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from call_bot.api.routes.webapp.auth import get_telegram_user
from libs.i18n import _lang_var


async def _run_get_user(init_data: str):
    request = MagicMock()
    request.headers = {"Authorization": f"tma {init_data}"}
    container = MagicMock()
    container.get = AsyncMock(return_value=SimpleNamespace(bot_token=BOT_TOKEN))
    request.state.dishka_container = container
    return await get_telegram_user(request)


class TestGetTelegramUserSetsLang:
    async def test_uz_init_data_sets_lang_uz(self) -> None:
        init_data = _make_init_data(
            BOT_TOKEN,
            user={"id": 42, "first_name": "John", "language_code": "uz"},
        )
        try:
            user = await _run_get_user(init_data)
            assert user.language_code == "uz"
            assert _lang_var.get() == "uz"
        finally:
            _lang_var.set("ru")

    async def test_ru_init_data_sets_lang_ru(self) -> None:
        init_data = _make_init_data(
            BOT_TOKEN,
            user={"id": 42, "first_name": "John", "language_code": "ru"},
        )
        try:
            await _run_get_user(init_data)
            assert _lang_var.get() == "ru"
        finally:
            _lang_var.set("ru")

    async def test_absent_language_code_defaults_to_ru(self) -> None:
        init_data = _make_init_data(BOT_TOKEN, user={"id": 42, "first_name": "John"})
        try:
            await _run_get_user(init_data)
            assert _lang_var.get() == "ru"
        finally:
            _lang_var.set("ru")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/api/webapp/test_auth.py::TestGetTelegramUserSetsLang -v`
Expected: FAIL — `test_uz_init_data_sets_lang_uz` asserts `_lang_var.get() == "uz"` but the dependency does not set it yet (stays `"ru"`).

- [ ] **Step 3: Set `_lang_var` at the boundary**

In `call_bot/api/routes/webapp/auth.py`, update the import and `get_telegram_user`:

```python
from libs.i18n import _lang_var, detect_lang
```

```python
    try:
        user = validate_init_data(init_data, settings.bot_token)
    except ValueError as e:
        logger.warning("webapp_auth_failed", reason=str(e))
        raise HTTPException(status_code=401, detail=str(e)) from None

    _lang_var.set(detect_lang(user.language_code))  # webapp language boundary
    logger.debug("webapp_auth_ok", user_id=user.id, lang=_lang_var.get())
    return user
```

(Replace the existing final two lines `logger.debug("webapp_auth_ok", user_id=user.id)` + `return user`.)

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/api/webapp/test_auth.py -v`
Expected: PASS (new `TestGetTelegramUserSetsLang` green + all existing `TestValidateInitData` green).

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/auth.py tests/call_bot/api/webapp/test_auth.py
git commit -m "fix(webapp): set _lang_var from initData at the get_telegram_user boundary"
```

---

### Task 5: Drift-lock — render layer must not override language from call state

Write the drift-lock FIRST so it is RED while the overrides still exist; Task 6 removes them and turns it GREEN.

**Files:**
- Test: `tests/call_bot/test_render_lang_override_drift.py` (new)

- [ ] **Step 1: Write the drift-lock test**

Create `tests/call_bot/test_render_lang_override_drift.py`:

```python
"""Drift-lock: render paths must not override _lang_var from call_state.lang.

Language is resolved per transport boundary (Telegram=LangMiddleware,
webapp=get_telegram_user). The ONLY legitimate site that derives language
from call_state is the Unitalk webhook renderer (no live language signal).
Any new `_lang_var.set(... call_state.lang ...)` outside that allowlist
reintroduces the uz->ru flip — fail loudly.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

# Files swept for the forbidden override (the design's render layer).
_SCOPE = (
    "call_bot/services/tab_render_coordinator.py",
    "call_bot/features/trainee/handlers/card.py",
    "call_bot/api/routes/webapp/form.py",
    "call_bot/api/routes/webapp/contact.py",
)

# The ONE permitted site (legitimate webhook language boundary).
_ALLOWLIST = ("call_bot/services/webhook_card_renderer.py",)

# `_lang_var.set( ... call_state.lang ... )` on a single line.
_OVERRIDE = re.compile(r"_lang_var\.set\([^)]*call_state\.lang")


def test_render_layer_has_no_call_state_lang_override() -> None:
    offenders: list[str] = []
    for rel in _SCOPE:
        text = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        if _OVERRIDE.search(text):
            offenders.append(rel)
    assert not offenders, (
        "Forbidden _lang_var.set(...call_state.lang...) found in: "
        f"{offenders}. Language must come from the transport boundary, not a "
        "stale per-contact value."
    )


def test_allowlisted_webhook_site_still_sets_from_call_state() -> None:
    # The webhook renderer is the one legitimate call_state.lang language
    # source — assert it stays, so we never silently lose the webhook's
    # only language signal.
    text = (_REPO_ROOT / _ALLOWLIST[0]).read_text(encoding="utf-8")
    assert _OVERRIDE.search(text), (
        "webhook_card_renderer must keep _lang_var.set(...call_state.lang...) "
        "— it is the webhook's only language source."
    )
```

- [ ] **Step 2: Run the drift-lock to verify it is RED**

Run: `pytest tests/call_bot/test_render_lang_override_drift.py -v`
Expected: `test_render_layer_has_no_call_state_lang_override` FAILS (offenders: `tab_render_coordinator.py`, `card.py`, `form.py`); `test_allowlisted_webhook_site_still_sets_from_call_state` PASSES.

- [ ] **Step 3: Commit the RED drift-lock**

```bash
git add tests/call_bot/test_render_lang_override_drift.py
git commit -m "test(lang): drift-lock forbidding call_state.lang overrides in render layer"
```

---

### Task 6: Remove the three `call_state.lang` overrides (drift-lock + E2E go GREEN)

This is the core bugfix. Write the E2E regression (RED, shows Russian), then remove the overrides — both the E2E and the Task 5 drift-lock turn GREEN.

**Files:**
- Modify: `call_bot/services/tab_render_coordinator.py`, `call_bot/features/trainee/handlers/card.py`, `call_bot/api/routes/webapp/form.py`
- Test: `tests/call_bot/scenarios/test_lang_no_flip_e2e.py` (new)

- [ ] **Step 1: Write the E2E regression test (RED)**

Create `tests/call_bot/scenarios/test_lang_no_flip_e2e.py`:

```python
"""E2E regression: an Uzbek manager sees Uzbek immediately, no ru->uz flip.

The override `_lang_var.set(call_state.lang)` inside the tab-switch render
painted Russian for a NOT-yet-called contact (call_state.lang defaults to
"ru"). Removing it keeps the live LangMiddleware value (uz). The card-open +
switch-to-обзвон state is gated by _card_open_block, so we reach _fetch_card
by seeding active_tab + current_contact_id via the real session repo
(reachable-by-construction).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.redis_session import RedisTraineeSession
from db.migrate import run_migrations
from libs.config import Settings
from tests.mock_server import MockTelegramBot
from tests.mock_server.e2e_harness import build_e2e_bot
from libs.templates.main_keyboard import TabSwitch

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # matches seeded_trainee + the uz e2e bot user_id


@pytest_asyncio.fixture(loop_scope="session")
async def e2e_bot_uz(
    test_pool: asyncpg.Pool, cleanup_pg: None, settings: Settings
) -> AsyncIterator[MockTelegramBot]:
    """An e2e bot whose simulated user has language_code='uz'."""
    del cleanup_pg
    await run_migrations(test_pool)
    async for mock_bot in build_e2e_bot(test_pool, settings, language_code="uz"):
        yield mock_bot


async def _seed_contact(pool: asyncpg.Pool) -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to, noanswer_streak)
           VALUES ('Kandidatka', 'assigned', $1, 0) RETURNING id""",
        _TG,
    )
    return contact_id


async def test_uz_manager_sees_uzbek_card_on_tab_switch_no_flip(  # type: ignore[no-untyped-def]
    e2e_bot_uz, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    # /start installs the obzvon main message (active_tab="obzvon").
    await e2e_bot_uz.send_message("/start")
    contact_id = await _seed_contact(test_pool)

    session = RedisTraineeSession(e2e_bot_uz._redis)
    main_msg_id = await session.get_main_msg_id(_TG)
    assert main_msg_id is not None

    # Reachable-by-construction: a not-yet-called card is "open" while the
    # active tab is "потенциальные" (the natural transition is blocked, so we
    # seed it). Switching back to обзвон then runs _fetch_card.
    await session.save_current_contact_id(_TG, contact_id)
    await session.save_active_tab(_TG, "potential")

    # Switch to обзвон — the update carries language_code="uz" -> _lang_var=uz.
    await e2e_bot_uz.click_button(TabSwitch(to="obzvon").pack())

    main = e2e_bot_uz.get_message(main_msg_id)
    assert main is not None
    assert main.text is not None
    # Uzbek header from the first render — the override no longer forces ru.
    assert "📋 Kontakt kartasi" in main.text
    assert "📋 Карточка контакта" not in main.text
```

- [ ] **Step 2: Run the E2E to verify it is RED**

Run: `pytest tests/call_bot/scenarios/test_lang_no_flip_e2e.py -v`
Expected: FAIL — the override sets `_lang_var="ru"` inside `_fetch_card`, so the main message contains `📋 Карточка контакта` (RU), and the assertion for `📋 Kontakt kartasi` fails.

- [ ] **Step 3: Remove the tab-switch override**

In `call_bot/services/tab_render_coordinator.py`, in `_fetch_card` (~line 300) delete the override line so the method becomes:

```python
            return None
        return build_card_content(
            data,
            webapp_url=self._settings.call.webapp_url,
        )
```

Then remove the now-unused import `from libs.i18n import _lang_var` (line 39).

- [ ] **Step 4: Remove the card-refresh override**

In `call_bot/features/trainee/handlers/card.py`, in `on_refresh` (~line 179) delete the override so the block becomes:

```python
        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            fire_and_forget_render(
                callback.bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )
```

Then remove the now-unused import `from libs.i18n import _lang_var` (line 25).

- [ ] **Step 5: Remove the webapp form-save override**

In `call_bot/api/routes/webapp/form.py`, in `_try_rerender_card` (~line 138) delete the override so the block becomes:

```python
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            if data.msg_id is None:
                return
            await render_card(
                bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )
```

Then remove the now-unused import `from libs.i18n import _lang_var` (line 30).

- [ ] **Step 6: Run the E2E + drift-lock + the affected modules' existing tests to verify GREEN**

Run:
```bash
pytest tests/call_bot/scenarios/test_lang_no_flip_e2e.py tests/call_bot/test_render_lang_override_drift.py -v
pytest tests/call_bot/features/trainee/ tests/call_bot/api/webapp/ -q
```
Expected: the E2E PASSES (`📋 Kontakt kartasi` present), the drift-lock's `test_render_layer_has_no_call_state_lang_override` PASSES, and the existing trainee/webapp tests stay green.

- [ ] **Step 7: Verify no leftover unused `_lang_var` imports (ruff)**

Run: `ruff check call_bot/services/tab_render_coordinator.py call_bot/features/trainee/handlers/card.py call_bot/api/routes/webapp/form.py`
Expected: no `F401` unused-import findings.

- [ ] **Step 8: Commit**

```bash
git add call_bot/services/tab_render_coordinator.py call_bot/features/trainee/handlers/card.py call_bot/api/routes/webapp/form.py tests/call_bot/scenarios/test_lang_no_flip_e2e.py
git commit -m "fix(lang): remove call_state.lang render overrides (fixes uz->ru flip)"
```

---

### Task 7: `contact.py` clarifying comment (no behaviour change)

The add-contact main re-render needs no code change — `get_telegram_user` (Task 4) already set `_lang_var` from initData before the endpoint body runs, and `fire_and_forget_batch_render` inherits that context. Add a one-line comment so a future reader does not "fix" it by re-adding an override.

**Files:**
- Modify: `call_bot/api/routes/webapp/contact.py`

- [ ] **Step 1: Add the comment**

In `call_bot/api/routes/webapp/contact.py`, inside `_close_add_contact_block`, immediately before the `fire_and_forget_batch_render(` call (~line 112), add:

```python
            # Language is already set by get_telegram_user (the webapp boundary)
            # from initData; this background render inherits that _lang_var via
            # the copied task context. Do NOT set _lang_var from call_state here.
```

- [ ] **Step 2: Verify nothing broke (webapp contact tests)**

Run: `pytest tests/call_bot/api/webapp/test_contact.py -q`
Expected: PASS (comment-only change).

- [ ] **Step 3: Commit**

```bash
git add call_bot/api/routes/webapp/contact.py
git commit -m "docs(webapp): note language comes from the auth boundary in add-contact render"
```

---

### Task 8: Full regression + spec sync (FINAL task)

**Files:**
- Possibly modify: `docs/call/*.md` and/or `docs/call/system/*.md` (only if a spec mentions card/main-menu language)

- [ ] **Step 1: Run the default test scope to confirm a clean tree**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (no regressions from any task). Note the pass count for the handoff.

- [ ] **Step 2: Spec-sync decision — grep for any spec describing card/main-menu language**

Per design §6 this is a cross-cutting bugfix, NOT a new feature, so do NOT create a new `docs/call/<feature>.md` + `system/` pair. Check whether an existing spec needs a one-line note:

Run:
```bash
grep -rln "Карточка контакта\|Kontakt kartasi\|Помощник\|Yordamchi\|язык\|language\|_lang_var" docs/call/ docs/call/system/
```

- [ ] **Step 3: Add a one-line note IF a relevant spec exists**

- If a `docs/call/system/<feature>.md` describes how the contact card / main-menu chooses its language: add ONE line (English, system spec) — e.g. *"Language is resolved per transport boundary via `_lang_var` (Telegram → `LangMiddleware`, webapp → `get_telegram_user`, webhook → `webhook_card_renderer`); render code never overrides it from `call_state.lang`."*
- If NO such spec exists: make NO doc change (record the proof in the commit/handoff: `grep` found no card/main-menu language spec).
- Do NOT touch a flat `docs/call/<feature>.md` manager spec with technical detail (`_lang_var` is a code name → system spec only). Do NOT touch `CLAUDE.md` / `.claude/rules/*`.

- [ ] **Step 4: Commit (only if a doc was changed)**

```bash
git add docs/call/system/<file>.md
git commit -m "docs(call): note per-boundary language resolution in <feature> system spec"
```

If no doc changed, skip this step and state in the handoff that spec sync was a verified no-op.

---

## Self-Review (run after writing — completed)

**1. Spec coverage** (design sections → tasks):
- §3.1 `detect_lang` → Task 1 ✅
- §3.2 `LangMiddleware` uses `detect_lang`, drop vestigial params → Task 2 ✅
- §3.3 `get_telegram_user` sets `_lang_var` → Task 4 ✅
- §3.4 remove tab-switch + card-refresh overrides → Task 6 (steps 3-4) ✅
- §3.5 remove form.py override → Task 6 (step 5) ✅
- §3.6 `contact.py` comment-only → Task 7 ✅
- §3.7 `webhook_card_renderer.py` no change → enforced by drift-lock allowlist (Task 5) ✅
- §3.8 `call_state.lang` kept → no removal task; drift-lock asserts the webhook site stays ✅
- §5 tests: `detect_lang` unit (Task 1), `LangMiddleware` green (Task 2), `get_telegram_user` boundary (Task 4), drift-lock (Task 5), E2E regression + mock parity (Tasks 3, 6) ✅
- §6 spec sync → Task 8 ✅

**2. Placeholder scan:** every code step shows complete code; every run step shows the exact command + expected result. No TBD/"handle edge cases"/"similar to". ✅

**3. Type/name consistency:** `detect_lang(code: str | None) -> str` used identically in Tasks 1/2/4; `_lang_var` import path `from libs.i18n import _lang_var, detect_lang` consistent; `language_code` param name consistent across `UpdateBuilder`/`MockTelegramBot`/`build_e2e_bot`; `TabSwitch(to="obzvon").pack()`, `RedisTraineeSession(redis)`, `get_main_msg_id`/`save_active_tab`/`save_current_contact_id` match the verified source signatures; card header literals match `contact_card.py:14-15`. ✅

**4. Ordering soundness:** Task 3 (mock parity) precedes the Task 6 E2E that needs it; Task 5 drift-lock is RED before Task 6 removal turns it GREEN; Task 6 E2E is RED before the same removal turns it GREEN; Task 4 boundary fix is independent and lands before the FINAL regression. ✅

---

## Execution Handoff

After Execute completes, run `/clear` then the post-work sequence in a fresh session per `.claude/rules/development-plan.md`:
`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.

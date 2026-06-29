# Phase 76: Bot–Webapp Integration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable contact editing during calls via ✏️ inline button that opens the existing Mini App. CALL_ANSWER webhook triggers the button; PUT /form re-renders card after save.

**Architecture:** CALL_ANSWER webhook sets `answered=True` in RedisCallState → `render_card` adds WebAppInfo button when `show_edit=True`. PUT /form endpoint re-renders card after save (best-effort). No `web_app_data` handler — inline buttons don't generate it.

**Tech Stack:** Python 3.13, FastAPI, aiogram, Redis, Dishka DI

---

### Task 1: ContactState — add `answered` field

**Files:**
- Modify: `call_bot/models/call_state.py`
- Test: `tests/call_bot/models/test_call_state.py` (create if missing)

- [ ] **Step 1: Write test for answered field**

```python
# tests/call_bot/models/test_call_state.py
"""Tests for ContactState model."""

from call_bot.models.call_state import ContactState


class TestContactStateAnswered:
    def test_default_false(self) -> None:
        state = ContactState()
        assert state.answered is False

    def test_explicit_true(self) -> None:
        state = ContactState(answered=True)
        assert state.answered is True

    def test_frozen(self) -> None:
        state = ContactState(answered=True)
        import pytest
        with pytest.raises(AttributeError):
            state.answered = False  # type: ignore[misc]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/call_bot/models/test_call_state.py -v`
Expected: FAIL — `TypeError: unexpected keyword argument 'answered'`

- [ ] **Step 3: Add `answered` field to ContactState**

```python
# call_bot/models/call_state.py — add field after `cause`
    answered: bool = False
```

Full file becomes:
```python
@dataclass(frozen=True, slots=True)
class ContactState:
    result: CallResult | None = None
    seconds_talk: int = 0
    started_at: float | None = None
    phone: str | None = None
    before_call_error: CallError | None = None
    lang: str = "ru"
    cause: int | None = None
    answered: bool = False
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/call_bot/models/test_call_state.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```
git add call_bot/models/call_state.py tests/call_bot/models/test_call_state.py
git commit -m "feat(call_state): add answered field for CALL_ANSWER tracking"
```

---

### Task 2: RedisCallState — `set_answered` + read `answered` in `get_state`

**Files:**
- Modify: `call_bot/repositories/redis_call_state.py`
- Test: `tests/call_bot/repositories/test_redis_call_state.py` (existing file — add tests)

- [ ] **Step 1: Write tests for set_answered and answered in get_state**

Add to existing test file (`tests/call_bot/repositories/test_redis_call_state.py`). If file doesn't exist, create it. Tests need a real Redis instance (use the `redis_client` fixture from conftest) or mock Redis. Follow existing test patterns in the file.

```python
# Add to tests/call_bot/repositories/test_redis_call_state.py

class TestSetAnswered:
    async def test_sets_answered_flag(self, call_state: RedisCallState) -> None:
        """set_answered sets answered=True in existing blob."""
        await call_state.set_calling(telegram_id=100, contact_id=1, phone="+7900", started_at=1000.0)
        await call_state.set_answered(telegram_id=100, contact_id=1)
        state = await call_state.get_state(100, 1)
        assert state.answered is True

    async def test_preserves_existing_fields(self, call_state: RedisCallState) -> None:
        """set_answered preserves phone, started_at, lang from set_calling."""
        await call_state.set_calling(telegram_id=100, contact_id=1, phone="+7900", started_at=1000.0, lang="uz")
        await call_state.set_answered(telegram_id=100, contact_id=1)
        state = await call_state.get_state(100, 1)
        assert state.phone == "+7900"
        assert state.started_at == 1000.0
        assert state.lang == "uz"

    async def test_no_existing_state_creates_minimal_blob(self, call_state: RedisCallState) -> None:
        """set_answered on empty state creates blob with answered=True."""
        await call_state.set_answered(telegram_id=100, contact_id=1)
        state = await call_state.get_state(100, 1)
        assert state.answered is True


class TestSetCallingResetsAnswered:
    async def test_resets_answered_to_false(self, call_state: RedisCallState) -> None:
        """set_calling resets answered flag (new call cycle)."""
        await call_state.set_answered(telegram_id=100, contact_id=1)
        await call_state.set_calling(telegram_id=100, contact_id=1, phone="+7900", started_at=2000.0)
        state = await call_state.get_state(100, 1)
        assert state.answered is False


class TestGetStateAnswered:
    async def test_default_false_when_missing(self, call_state: RedisCallState) -> None:
        """get_state returns answered=False when field not in blob."""
        state = await call_state.get_state(100, 999)
        assert state.answered is False


class TestGetBatchStatesAnswered:
    async def test_reads_answered_flag(self, call_state: RedisCallState) -> None:
        """get_batch_states reads answered from blob."""
        await call_state.set_calling(telegram_id=100, contact_id=1, phone="+7900", started_at=1000.0)
        await call_state.set_answered(telegram_id=100, contact_id=1)
        states = await call_state.get_batch_states(100, [1])
        assert states[1].answered is True
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/call_bot/repositories/test_redis_call_state.py -v -k "Answered"`
Expected: FAIL — `AttributeError: 'RedisCallState' object has no attribute 'set_answered'`

- [ ] **Step 3: Implement set_answered and update get_state/get_batch_states/set_calling**

In `call_bot/repositories/redis_call_state.py`:

Add `set_answered` method after `set_error`:
```python
    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def set_answered(self, telegram_id: int, contact_id: int) -> None:
        """Mark that the contact answered the call (CALL_ANSWER received)."""
        existing = await self._get_raw(telegram_id, contact_id)
        existing["answered"] = True
        await self._save_raw(telegram_id, contact_id, existing)
        logger.info(
            "call_state_answered",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

In `set_calling`, add `"answered": False` to the data dict:
```python
    async def set_calling(self, ...) -> None:
        data = {
            "started_at": started_at,
            "phone": phone,
            "result": None,
            "seconds_talk": 0,
            "before_call_error": None,
            "lang": lang,
            "answered": False,  # <-- ADD THIS
        }
```

In `get_state`, add `answered` to the ContactState constructor:
```python
        return ContactState(
            result=_parse_call_result(data.get("result")),
            seconds_talk=data.get("seconds_talk", 0),
            started_at=data.get("started_at"),
            phone=data.get("phone"),
            before_call_error=(
                CallError(data["before_call_error"])
                if data.get("before_call_error")
                else None
            ),
            lang=data.get("lang", "ru"),
            cause=data.get("cause"),
            answered=data.get("answered", False),  # <-- ADD THIS
        )
```

Same change in `get_batch_states` — add `answered=data.get("answered", False)` to the ContactState constructor inside the loop.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/repositories/test_redis_call_state.py -v -k "Answered"`
Expected: PASS

- [ ] **Step 5: Run full test suite to check no regressions**

Run: `python -m pytest tests/ -x -q`
Expected: All pass

- [ ] **Step 6: Commit**

```
git add call_bot/repositories/redis_call_state.py tests/call_bot/repositories/test_redis_call_state.py
git commit -m "feat(redis_call_state): add set_answered + answered flag in get_state"
```

---

### Task 3: Settings + StaticFiles + .env

**Files:**
- Modify: `libs/config.py`
- Modify: `api_main.py`
- Modify: `.env` (prod)
- Modify: `.env.test` (dev)
- Modify: `.env.example`
- Test: `tests/libs/test_config.py` (existing — add test)

- [ ] **Step 1: Write test**

```python
# Add to tests/libs/test_config.py or create if missing

def test_webapp_url_default_empty() -> None:
    from libs.config import CallBotConfig
    config = CallBotConfig()
    assert config.webapp_url == ""

def test_webapp_url_set() -> None:
    from libs.config import CallBotConfig
    config = CallBotConfig(webapp_url="https://example.com/webapp")
    assert config.webapp_url == "https://example.com/webapp"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/libs/test_config.py -v -k "webapp_url"`
Expected: FAIL — `unexpected keyword argument 'webapp_url'`

- [ ] **Step 3: Add webapp_url to CallBotConfig**

In `libs/config.py`, add to `CallBotConfig`:
```python
class CallBotConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    # ... existing fields ...

    # Mini App URL (served by FastAPI StaticFiles)
    webapp_url: str = ""
```

- [ ] **Step 4: Add StaticFiles mount to api_main.py**

In `api_main.py`, add import and mount after webapp router:
```python
from fastapi.staticfiles import StaticFiles

# In create_app(), after app.include_router(webapp_router):
app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")
```

- [ ] **Step 5: Add CALL__WEBAPP_URL to .env files**

`.env` (prod):
```
CALL__WEBAPP_URL=https://bots-prod.duckdns.org/webapp
```

`.env.test` (dev):
```
CALL__WEBAPP_URL=https://harbourless-janel-twitchingly.ngrok-free.dev/webapp
```

`.env.example`:
```
# Mini App URL (webapp served by FastAPI StaticFiles)
# CALL__WEBAPP_URL=https://your-domain.duckdns.org/webapp
```

- [ ] **Step 6: Run test to verify it passes**

Run: `python -m pytest tests/libs/test_config.py -v -k "webapp_url"`
Expected: PASS

- [ ] **Step 7: Commit**

```
git add libs/config.py tests/libs/test_config.py
git commit -m "feat(config): add webapp_url to CallBotConfig"
```

---

### Task 4: CardFlags — `show_edit` + Templates — `btn_edit()`

**Files:**
- Modify: `call_bot/models/render_flags.py`
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Test: `tests/call_bot/features/trainee/test_render.py` (existing — add tests)

- [ ] **Step 1: Write tests**

```python
# Add to tests/call_bot/features/trainee/test_render.py

class TestCardFlagsShowEdit:
    def test_default_false(self) -> None:
        flags = CardFlags()
        assert flags.show_edit is False

    def test_explicit_true(self) -> None:
        flags = CardFlags(show_edit=True)
        assert flags.show_edit is True


class TestBtnEditTemplate:
    def test_btn_edit_russian(self) -> None:
        from libs.i18n import _lang_var
        _lang_var.set("ru")
        text = ContactCardTemplates.btn_edit()
        assert "Изменить" in text
        assert "✏️" in text

    def test_btn_edit_uzbek(self) -> None:
        from libs.i18n import _lang_var
        _lang_var.set("uz")
        text = ContactCardTemplates.btn_edit()
        assert "O'zgartirish" in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/call_bot/features/trainee/test_render.py -v -k "ShowEdit or BtnEdit"`
Expected: FAIL

- [ ] **Step 3: Add show_edit to CardFlags**

In `call_bot/models/render_flags.py`:
```python
@dataclass(frozen=True, slots=True)
class CardFlags:
    show_call: bool = False
    is_calling: bool = False
    show_back: bool = True
    has_result: bool = False
    result_text: str | None = None
    calling_text: str | None = None
    show_disposition: bool = False
    disposition_type: Literal["answer", "not_reached"] | None = None
    selected_disposition: str | None = None
    show_edit: bool = False  # <-- ADD
```

- [ ] **Step 4: Add btn_edit to ContactCardTemplates**

In `call_bot/features/trainee/templates/contact_card.py`, add after `btn_refresh`:
```python
    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Изменить", uz="✏️ O'zgartirish")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/features/trainee/test_render.py -v -k "ShowEdit or BtnEdit"`
Expected: PASS

- [ ] **Step 6: Commit**

```
git add call_bot/models/render_flags.py call_bot/features/trainee/templates/contact_card.py
git commit -m "feat(card): add show_edit flag and btn_edit template"
```

---

### Task 5: render_card — ✏️ button logic

**Files:**
- Modify: `call_bot/features/trainee/render_card.py`
- Test: `tests/call_bot/features/trainee/test_render.py` (existing — add tests)

- [ ] **Step 1: Write tests for show_edit logic in format_card_text**

```python
# Add to tests/call_bot/features/trainee/test_render.py

class TestFormatCardTextShowEdit:
    """Tests for ✏️ button visibility based on answered flag."""

    def test_calling_answered_shows_edit(self) -> None:
        """CALLING + answered=True → show_edit=True."""
        contact = _make_contact(name="Test")
        state = ContactState(started_at=1000.0, answered=True)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is True
        assert flags.is_calling is True

    def test_calling_not_answered_no_edit(self) -> None:
        """CALLING + answered=False → show_edit=False."""
        contact = _make_contact(name="Test")
        state = ContactState(started_at=1000.0, answered=False)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False

    def test_done_answer_disposition_buttons_no_edit(self) -> None:
        """DONE (ANSWER) + no disposition → disposition buttons, no edit."""
        contact = _make_contact(name="Test")
        state = ContactState(result=CallResult.ANSWER, seconds_talk=10, cause=16, answered=True)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_disposition is True
        assert flags.show_edit is False

    def test_done_answer_retryable_disposition_shows_edit(self) -> None:
        """DONE (ANSWER) + retryable disposition selected → show_edit=True."""
        contact = _make_contact(name="Test")
        contact = Contact(**{**contact.__dict__, "disposition": Disposition.NOT_TALKED})
        state = ContactState(result=CallResult.ANSWER, seconds_talk=10, cause=16, answered=True)
        _, flags = format_card_text(contact, state, Disposition.NOT_TALKED, phones=_make_phones())
        assert flags.show_edit is True
        assert flags.show_call is True

    def test_done_answer_nonretryable_disposition_shows_edit(self) -> None:
        """DONE (ANSWER) + non-retryable disposition → show_edit=True, no call."""
        contact = _make_contact(name="Test")
        state = ContactState(result=CallResult.ANSWER, seconds_talk=10, cause=16, answered=True)
        _, flags = format_card_text(contact, state, Disposition.WANTS_PROGRAM, phones=_make_phones())
        assert flags.show_edit is True
        assert flags.show_call is False

    def test_done_noanswer_no_edit(self) -> None:
        """DONE (NOANSWER) → no edit even if answered was somehow True."""
        contact = _make_contact(name="Test")
        state = ContactState(result=CallResult.NOANSWER, cause=16, answered=False)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False

    def test_initial_no_edit(self) -> None:
        """INITIAL state → no edit."""
        contact = _make_contact(name="Test")
        state = ContactState()
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False
```

- [ ] **Step 2: Write tests for build_card_keyboard with ✏️ button**

```python
# Add to tests/call_bot/features/trainee/test_render.py

class TestBuildCardKeyboardEdit:
    """Tests for ✏️ WebAppInfo button in keyboard."""

    def test_calling_answered_has_refresh_and_edit(self) -> None:
        """CALLING + answered → [🔄] [✏️] in same row."""
        flags = CardFlags(is_calling=True, show_back=False, show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows) == 1  # single row with 2 buttons
        assert len(rows[0]) == 2
        assert "Обновить" in rows[0][0].text or "Yangilash" in rows[0][0].text
        assert rows[0][1].web_app is not None
        assert "contact_id=42" in rows[0][1].web_app.url

    def test_call_and_edit_same_row(self) -> None:
        """📞 + ✏️ in same row, ◀️ below."""
        flags = CardFlags(show_call=True, show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows[0]) == 2  # call + edit
        assert len(rows[1]) == 1  # back

    def test_edit_alone_with_back(self) -> None:
        """✏️ alone + ◀️ (non-retryable disposition)."""
        flags = CardFlags(show_edit=True, show_call=False)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows) == 2
        assert rows[0][0].web_app is not None
        assert "К списку" in rows[1][0].text or "Ro'yxatga" in rows[1][0].text

    def test_no_edit_without_webapp_url(self) -> None:
        """show_edit=True but no webapp_url → no ✏️ button."""
        flags = CardFlags(show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="")
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None

    def test_disposition_buttons_no_edit(self) -> None:
        """Disposition mode → no ✏️ even if show_edit."""
        flags = CardFlags(show_disposition=True, disposition_type="answer", show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `python -m pytest tests/call_bot/features/trainee/test_render.py -v -k "ShowEdit or KeyboardEdit"`
Expected: FAIL

- [ ] **Step 4: Update format_card_text to set show_edit**

In `call_bot/features/trainee/render_card.py`, update `format_card_text()`:

For DONE state with result + disposition selected (the `if disposition is not None:` branch):
```python
        if disposition is not None:
            header_result = ContactCardTemplates.section_call_result()
            header_choice = ContactCardTemplates.section_your_choice()
            return card_text, CardFlags(
                has_result=True,
                result_text=f"{header_result}\n{result_text}",
                selected_disposition=f"{header_choice}\n{DispositionTemplates.selected_text(disposition)}",
                show_back=True,
                show_call=disposition in _CALL_AFTER_DISPOSITIONS,
                show_edit=call_state.answered,  # <-- ADD
            )
```

For DONE state with non-system result, no disposition (the `if call_state.result not in SYSTEM_ERRORS:` branch) — `show_edit=False` (disposition buttons shown, ✏️ hidden). No change needed (default False).

For CALLING state (the `if call_state.started_at is not None:` branch):
```python
    if call_state.started_at is not None:
        return card_text, CardFlags(
            is_calling=True,
            show_back=False,
            calling_text=ContactCardTemplates.call_in_progress(),
            show_edit=call_state.answered,  # <-- ADD
        )
```

All other states: `show_edit=False` by default. No changes needed.

- [ ] **Step 5: Update build_card_keyboard to add WebAppInfo button**

In `call_bot/features/trainee/render_card.py`:

Add import at top:
```python
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
```

Change `build_card_keyboard` signature:
```python
def build_card_keyboard(
    contact_id: int,
    flags: CardFlags,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
```

Update body — add ✏️ button logic. Replace the function body:
```python
def build_card_keyboard(
    contact_id: int,
    flags: CardFlags,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    """Build inline keyboard for contact card based on flags."""
    if flags.show_disposition and flags.disposition_type:
        return build_disposition_keyboard(contact_id, flags.disposition_type)

    rows: list[list[InlineKeyboardButton]] = []

    # Row 1: call/refresh + edit (same row when both present)
    row1: list[InlineKeyboardButton] = []
    if flags.show_call:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_call(),
                callback_data=TraineeAction(
                    action="call", contact_id=contact_id
                ).pack(),
            )
        )
    if flags.is_calling:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_refresh(),
                callback_data=TraineeAction(
                    action="refresh", contact_id=contact_id
                ).pack(),
            )
        )
    if flags.show_edit and webapp_url:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_edit(),
                web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
            )
        )
    if row1:
        rows.append(row1)

    # Row 2: back
    if flags.show_back:
        rows.append(
            [
                InlineKeyboardButton(
                    text=ContactCardTemplates.btn_back(),
                    callback_data=TraineeAction(action="back").pack(),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)
```

- [ ] **Step 6: Update render_card to accept and pass webapp_url**

```python
async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(
        data.contact, data.call_state, data.contact.disposition,
        phones=data.phones,
    )

    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags, webapp_url=webapp_url)
    await _edit_or_send(bot, telegram_id, data.msg_id, full_text, kb, session)
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/features/trainee/test_render.py -v -k "ShowEdit or KeyboardEdit"`
Expected: PASS

- [ ] **Step 8: Run full test suite**

Run: `python -m pytest tests/ -x -q`
Expected: All pass (existing callers pass no webapp_url → default "" → no ✏️ → backward compatible)

- [ ] **Step 9: Commit**

```
git add call_bot/features/trainee/render_card.py call_bot/models/render_flags.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat(render_card): add edit button with WebAppInfo for answered calls"
```

---

### Task 6: Extract `_parse_meta` to shared util

**Files:**
- Create: `call_bot/api/routes/webhook_utils.py`
- Modify: `call_bot/api/routes/call_end.py` (change import)
- Test: `tests/call_bot/api/test_webhook_utils.py`

- [ ] **Step 1: Write test**

```python
# tests/call_bot/api/test_webhook_utils.py
"""Tests for shared webhook utilities."""

from call_bot.api.routes.webhook_utils import parse_meta


class TestParseMeta:
    def test_valid_meta(self) -> None:
        assert parse_meta("42:111222") == (42, 111222)

    def test_invalid_no_colon(self) -> None:
        assert parse_meta("no-colon") is None

    def test_invalid_non_numeric(self) -> None:
        assert parse_meta("abc:def") is None

    def test_empty_string(self) -> None:
        assert parse_meta("") is None

    def test_extra_colons(self) -> None:
        """Only first colon is the split point."""
        result = parse_meta("42:111:222")
        assert result is None  # "111:222" is not a valid int
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/call_bot/api/test_webhook_utils.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Create webhook_utils.py with parse_meta**

```python
# call_bot/api/routes/webhook_utils.py
"""Shared utilities for webhook route handlers."""


def parse_meta(meta: str) -> tuple[int, int] | None:
    """Parse 'contact_id:telegram_id' from Unitalk meta string."""
    parts = meta.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None
```

- [ ] **Step 4: Update call_end.py to import from webhook_utils**

In `call_bot/api/routes/call_end.py`:
- Remove the `_parse_meta` function definition
- Add import: `from call_bot.api.routes.webhook_utils import parse_meta`
- Replace `_parse_meta` with `parse_meta` in `handle_call_end` (line `ids = _parse_meta(payload.call.meta)` → `ids = parse_meta(payload.call.meta)`)

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/api/test_webhook_utils.py tests/call_bot/api/test_unitalk.py -v`
Expected: All PASS

- [ ] **Step 6: Commit**

```
git add call_bot/api/routes/webhook_utils.py call_bot/api/routes/call_end.py tests/call_bot/api/test_webhook_utils.py
git commit -m "refactor: extract parse_meta to shared webhook_utils"
```

---

### Task 7: CALL_ANSWER webhook handler

**Files:**
- Create: `call_bot/api/routes/call_answer.py`
- Modify: `call_bot/api/routes/__init__.py`
- Test: `tests/call_bot/api/test_unitalk.py` (existing — add tests)

- [ ] **Step 1: Write tests for CALL_ANSWER handling**

Add to `tests/call_bot/api/test_unitalk.py`:

```python
CALL_ANSWER_PAYLOAD = {
    "event": "CALL_ANSWER",
    "call": {
        "id": 1091944,
        "state": None,
        "meta": "42:111222",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 0,
        "secondsTalk": 0,
        "source": "API_CALL",
        "direction": "OUT",
        "cause": 16,
    },
}

_RENDER_ANSWER = "call_bot.api.routes.call_answer.render_card"


class TestCallAnswerProcessing:
    def test_sets_answered_in_call_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER_ANSWER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=CALL_ANSWER_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            cs.set_answered.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
            )

    def test_renders_card(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER_ANSWER, new_callable=AsyncMock) as mock_render:
                client.post(
                    "/webhook/unitalk",
                    json=CALL_ANSWER_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_render.assert_awaited_once()

    def test_ignores_missing_meta(self) -> None:
        cs = AsyncMock()
        payload = {
            "event": "CALL_ANSWER",
            "call": {**CALL_ANSWER_PAYLOAD["call"], "meta": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_answered.assert_not_awaited()

    def test_returns_200_on_render_error(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        cf = AsyncMock()
        cf.get_card_data.side_effect = Exception("render boom")
        app = _make_app(call_state=cs, card_fetcher=cf)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=CALL_ANSWER_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/call_bot/api/test_unitalk.py -v -k "CallAnswer"`
Expected: FAIL — `cs.set_answered.assert_awaited_once_with` fails (currently CALL_ANSWER is just logged)

- [ ] **Step 3: Create call_answer.py**

```python
# call_bot/api/routes/call_answer.py
"""Unitalk CALL_ANSWER webhook handler — person picked up the phone."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from fastapi import Response

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from call_bot.api.routes.webhook_utils import parse_meta
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


async def handle_call_answer(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    settings: Settings,
) -> Response:
    """Process CALL_ANSWER event: set answered flag, render card with ✏️ button."""
    if not payload.call.meta:
        logger.warning("call_answer_no_meta")
        return Response(status_code=200)

    ids = parse_meta(payload.call.meta)
    if not ids:
        logger.warning("call_answer_invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    logger.info(
        "webhook_call_answer",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_id=payload.call.id,
    )

    try:
        await call_state.set_answered(telegram_id=telegram_id, contact_id=contact_id)
    except (ConnectionError, TimeoutError):
        logger.exception(
            "call_answer_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return Response(status_code=200)

    # Re-render card with ✏️ button (best-effort, with timeout)
    try:
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            await render_card(
                bot, telegram_id, data, session,
                webapp_url=settings.call.webapp_url,
            )
    except* ContactNotFoundError:
        logger.warning(
            "call_answer_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* (ConnectionError, TimeoutError, asyncio.TimeoutError):
        logger.exception("call_answer_render_failed", telegram_id=telegram_id)

    return Response(status_code=200)
```

- [ ] **Step 4: Update __init__.py dispatch**

In `call_bot/api/routes/__init__.py`:

Add import:
```python
from call_bot.api.routes.call_answer import handle_call_answer
```

Add CALL_ANSWER branch before CALL_END:
```python
@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
    settings: FromDishka[Settings],  # <-- ADD (6 deps — acceptable for dispatcher, no business logic)
) -> Response:
    """Dispatch Unitalk webhook by event type."""
    logger.info("webhook_received", webhook_event=payload.event)

    if payload.event == "CALL_ANSWER":  # <-- ADD block
        return await handle_call_answer(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    if payload.event == "CALL_END":
        return await handle_call_end(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            call_marker=call_marker,
        )

    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )
    return Response(status_code=200)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/api/test_unitalk.py -v -k "CallAnswer"`
Expected: PASS

- [ ] **Step 6: Run full webhook tests**

Run: `python -m pytest tests/call_bot/api/test_unitalk.py -v`
Expected: All PASS (no regressions in CALL_END tests)

- [ ] **Step 7: Commit**

```
git add call_bot/api/routes/call_answer.py call_bot/api/routes/__init__.py tests/call_bot/api/test_unitalk.py
git commit -m "feat: CALL_ANSWER webhook handler with edit button rendering"
```

---

### Task 8: Trainee card handlers — pass webapp_url to render_card

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`
- Modify: `call_bot/api/routes/call_end.py`
- Test: existing tests — verify no regressions

- [ ] **Step 1: Update card.py handlers to inject Settings and pass webapp_url**

In `call_bot/features/trainee/handlers/card.py`:

Add import:
```python
from libs.config import Settings
```

Update `on_contact`:
```python
    @router.callback_query(TraineeAction.filter(F.action == "contact"))
    @inject
    async def on_contact(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],  # <-- ADD
    ) -> None:
        """Show contact card."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id

        cid = callback_data.contact_id
        try:
            data = await card_fetcher.get_card_data(telegram_id, cid)
        except ContactNotFoundError:
            text = ContactCardTemplates.contact_not_found()
            await callback.answer(text, show_alert=False)
            return

        await render_card(
            callback.bot, telegram_id, data, trainee_session,
            webapp_url=settings.call.webapp_url,
        )
        await callback.answer()
```

Update `on_call`:
```python
    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        contact_caller: FromDishka[ContactCaller],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],  # <-- ADD
    ) -> None:
        # ... existing code ...
        await render_card(
            callback.bot, telegram_id,
            replace(data, call_state=new_state),
            trainee_session,
            webapp_url=settings.call.webapp_url,
        )
```

Update `on_refresh`:
```python
    @router.callback_query(TraineeAction.filter(F.action == "refresh"))
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        history_refresher: FromDishka[CallHistoryRefresher],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],  # <-- ADD
    ) -> None:
        # ... existing code ...
        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            await render_card(
                callback.bot, telegram_id, data, trainee_session,
                webapp_url=settings.call.webapp_url,
            )
```

- [ ] **Step 2: Update call_end.py to pass webapp_url**

In `call_bot/api/routes/call_end.py`:

Add `settings: Settings` parameter to `handle_call_end`:
```python
async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    call_marker: ContactCallMarker,
    settings: Settings,  # <-- ADD
) -> Response:
```

Add import:
```python
from libs.config import Settings
```

Update render_card call:
```python
        await render_card(
            bot, telegram_id, data, session,
            webapp_url=settings.call.webapp_url,
        )
```

Update `__init__.py` to pass `settings` to `handle_call_end`:
```python
    if payload.event == "CALL_END":
        return await handle_call_end(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            call_marker=call_marker,
            settings=settings,  # <-- ADD
        )
```

- [ ] **Step 3: Run full test suite**

Run: `python -m pytest tests/ -x -q`
Expected: All pass. Existing tests use `webapp_url=""` by default → no ✏️ button → no behavior change.

- [ ] **Step 4: Commit**

```
git add call_bot/features/trainee/handlers/card.py call_bot/api/routes/call_end.py call_bot/api/routes/__init__.py
git commit -m "feat: pass webapp_url through all render_card callers"
```

---

### Task 9: PUT /form — card re-render after save

**Files:**
- Modify: `call_bot/api/routes/webapp/form.py`
- Test: `tests/call_bot/api/webapp/test_form.py` (existing — add tests)

- [ ] **Step 1: Write tests for card re-render after PUT**

Add to `tests/call_bot/api/webapp/test_form.py`. The test needs additional DI deps (Bot, CardDataFetcher, RedisTraineeSession, RedisCallState, Settings with webapp_url). Update `_MockFormProvider` to include them.

```python
# Add new provider with render deps
class _MockFormRenderProvider(Provider):
    """Extended provider for testing PUT with card re-render."""

    scope = Scope.REQUEST

    def __init__(
        self,
        reader: AsyncMock,
        writer: AsyncMock,
        settings: Settings,
        card_fetcher: AsyncMock,
        session: AsyncMock,
        bot: MagicMock,
    ) -> None:
        super().__init__()
        self._reader = reader
        self._writer = writer
        self._settings = settings
        self._card_fetcher = card_fetcher
        self._session = session
        self._bot = bot

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def form_reader(self) -> FormReader:
        return self._reader  # type: ignore[return-value]

    @provide
    def form_writer(self) -> FormWriter:
        return self._writer  # type: ignore[return-value]

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return self._card_fetcher  # type: ignore[return-value]

    @provide
    def session(self) -> RedisTraineeSession:
        return self._session  # type: ignore[return-value]

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot  # type: ignore[return-value]


class TestFormUpdateRerender:
    def test_rerenders_card_after_save(self) -> None:
        writer = AsyncMock()
        cf = AsyncMock()
        session = AsyncMock()
        bot = MagicMock()
        settings = Settings(
            bot_token=BOT_TOKEN, supabase_url="http://x", supabase_key="k",
            debug=True, call=CallBotConfig(webapp_url="https://example.com/webapp"),
        )
        # ... build app with _MockFormRenderProvider, POST, assert render_card called
        # (Full code depends on how form.py accesses deps — see Step 3)

    def test_skips_rerender_on_contact_mismatch(self) -> None:
        """If current card contact != saved contact, skip re-render."""
        # ...
```

Note: The exact test code depends on how the re-render is implemented. Write the implementation first (Step 3), then refine tests.

- [ ] **Step 2: Implement card re-render in form.py**

In `call_bot/api/routes/webapp/form.py`:

Add imports:
```python
import asyncio

from aiogram import Bot
from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var
```

Update `update_form` endpoint to accept new deps and re-render:
```python
@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = _get_user,
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
    card_fetcher: FromDishka[CardDataFetcher] = ...,  # type: ignore[assignment]
    bot: FromDishka[Bot] = ...,  # type: ignore[assignment]
    session: FromDishka[RedisTraineeSession] = ...,  # type: ignore[assignment]
    settings: FromDishka[Settings] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    """Update contact form data and re-render card."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone, country_code=p.country_code, is_primary=p.is_primary,
            has_telegram=p.has_telegram, telegram_username=p.telegram_username,
            has_whatsapp=p.has_whatsapp,
        )
        for p in body.phones
    ]
    try:
        await form_writer.update_form(
            contact_id, telegram_id=user.id,
            name=body.name, city=body.city, age=body.age,
            height=body.height, weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type, phones=phone_updates,
        )
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None

    logger.info("form_saved", contact_id=contact_id, user_id=user.id)

    # Re-render card with updated data (best-effort)
    await _try_rerender_card(
        user.id, contact_id, card_fetcher, bot, session, settings,
    )

    return {"ok": True}


async def _try_rerender_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    session: RedisTraineeSession,
    settings: Settings,
) -> None:
    """Re-render card after form save. Best-effort — errors logged, not raised."""
    try:
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            if data.msg_id is None:
                return
            await render_card(
                bot, telegram_id, data, session,
                webapp_url=settings.call.webapp_url,
            )
    except* ContactNotFoundError:
        logger.warning(
            "form_rerender_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* (ConnectionError, TimeoutError, asyncio.TimeoutError):
        logger.exception(
            "form_rerender_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

- [ ] **Step 3: Update api_main.py — no changes needed**

`CardDataFetcher`, `Bot`, `RedisTraineeSession`, `Settings` are already registered in `api_main.py` container via existing providers (`TraineeCardProvider`, `InfraProvider`, `TraineeSessionProvider`). Dishka auto-injects into the endpoint. Verify by checking `api_main.py` — `TraineeCardProvider()` is already there.

- [ ] **Step 4: Finalize tests and run**

Run: `python -m pytest tests/call_bot/api/webapp/test_form.py -v`
Expected: Existing tests pass (they don't provide render deps but `_try_rerender_card` catches all errors). New tests pass.

- [ ] **Step 5: Run full test suite**

Run: `python -m pytest tests/ -x -q`
Expected: All pass

- [ ] **Step 6: Commit**

```
git add call_bot/api/routes/webapp/form.py tests/call_bot/api/webapp/test_form.py
git commit -m "feat(form): re-render card after form save"
```

---

### Task 10: Update specs and rules

**Files:**
- Modify: `docs/call/trainee/call.md`
- Modify: `docs/call/trainee/contact-funnel.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Update call.md — add CALL_ANSWER state and ✏️ button**

Add after "### 3. CALLING" section a new subsection:

```markdown
### 3a. CALLING + ANSWERED — `state.started_at is not None and state.answered`
Человек поднял трубку (CALL_ANSWER webhook). Кнопка ✏️ открывает Mini App для редактирования.
\```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить] [✏️ Изменить]
\```
```

Update "Кнопки по состояниям" table to add CALLING+ANSWERED row and DONE+ANSWER disposition rows with ✏️.

Add "### Webhook CALL_ANSWER пришёл" flow:
```markdown
### Webhook CALL_ANSWER пришёл
\```
call_answer.py:handle_call_answer()
  → parse meta → contact_id, telegram_id
  → call_state.set_answered() → записать в Redis
  → card_fetcher.get_card_data() → render_card() → CALLING+ANSWERED (✏️ кнопка)
\```
```

Add Mini App section:
```markdown
### Mini App flow (✏️ Изменить)
\```
1. CALL_ANSWER → ✏️ кнопка (WebAppInfo) в карточке
2. Менеджер нажимает ✏️ → Mini App открывается
3. Редактирует данные → "Сохранить" → PUT /api/webapp/form/{id}
4. API сохраняет + перерисовывает карточку
5. Mini App закрывается → менеджер видит обновлённую карточку

Если CALL_END пришёл пока Mini App открыта:
- Webhook перерисовывает карточку (disposition кнопки)
- PUT re-render показывает обновлённые данные + disposition
- Оба рендера безопасны — _edit_or_send graceful
\```
```

- [ ] **Step 2: Update contact-funnel.md — ✏️ при disposition**

Add to "Кнопки после дозвона" section a note about ✏️:
```markdown
> ✏️ Изменить — кнопка редактирования (Mini App) появляется во всех ANSWER disposition состояниях. Скрыта пока disposition кнопки показаны, снова видна после выбора.
```

- [ ] **Step 3: Update handlers.md**

Add after item 22:
```markdown
23. **✏️ Edit button (Mini App)** — `InlineKeyboardButton(web_app=WebAppInfo(url=...))` appears when `call_state.answered=True`. URL from `settings.call.webapp_url`. Hidden during disposition selection. PUT `/form/{id}` triggers card re-render after save (best-effort)
24. **CALL_ANSWER webhook** — `call_answer.py:handle_call_answer()`. Parses meta, sets `answered=True` in RedisCallState, re-renders card with ✏️ button. Same DI deps as CALL_END minus `call_marker`
```

- [ ] **Step 4: Update project-structure.md**

Add to `call_bot/api/routes/` section:
```
      call_answer.py           # handle_call_answer() — CALL_ANSWER: set answered flag, render ✏️
      webhook_utils.py         # parse_meta() — shared meta parser for call_end + call_answer
```

- [ ] **Step 5: Commit**

```
git add docs/call/trainee/call.md docs/call/trainee/contact-funnel.md .claude/rules/handlers.md .claude/rules/project-structure.md
git commit -m "docs: update specs and rules for Phase 76 bot-webapp integration"
```

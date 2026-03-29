# Phase 59: Call Refresh (🔄 Обновить) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add 🔄 button in CALLING state so trainee can manually check call status when webhook is lost. Also return show_call=True for NOMONEY/SIP_NOT_FOUND (preserve batch progress).

**Architecture:** 🔄 button renders in `build_card_keyboard()` when `is_calling=True`. Handler `on_refresh()` checks 15sec timeout, queries Unitalk History API, updates Redis state, re-renders card. No new services — reuses `UnitalkService.get_call_history()` via re-added `CallHistoryReader` protocol.

**Tech Stack:** Python 3.13, aiogram callbacks, Dishka DI, Redis, Unitalk History API, structlog

**Spec:** `docs/call/trainee/call-refresh.md`

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `call_bot/services/protocols.py` | Re-add `CallHistoryReader` protocol |
| Modify | `call_bot/providers/unitalk.py` | Add `CallHistoryReader` to `AnyOf` |
| Modify | `call_bot/features/trainee/templates/contact_card.py` | +`btn_refresh()`, +`refresh_too_early()`, +`refresh_still_calling()`, +`refresh_api_error()` |
| Modify | `call_bot/features/trainee/render.py` | 🔄 in `build_card_keyboard()`, remove NOMONEY from `_NO_CALL_COMBOS`, remove SIP_NOT_FOUND from error no-call |
| Modify | `call_bot/features/trainee/handlers/card.py` | +`on_refresh()` handler |
| Modify | `call_bot/features/trainee/callbacks.py` | Update docstring: add "refresh" to action list |
| Test | `tests/call_bot/features/trainee/test_render.py` | 🔄 button tests, show_call changes |
| Test | `tests/call_bot/features/trainee/test_templates.py` | New template tests |
| Test | `tests/call_bot/features/trainee/test_card_refresh.py` | Handler unit tests for on_refresh |

---

### Task 1: CallHistoryReader protocol + provider wiring

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/providers/unitalk.py`
- Test: `tests/call_bot/providers/test_unitalk_provider.py` (if exists, verify protocol compliance)

- [ ] **Step 1: Add CallHistoryReader protocol**

```python
# call_bot/services/protocols.py — add after CallInitiator

@runtime_checkable
class CallHistoryReader(Protocol):
    """Refresh button — check call status via Unitalk History API."""

    async def get_call_history(
        self, *, phone: str, date_from: str, date_to: str,
    ) -> list[HistoryCallEntry]: ...
```

File already has `from __future__ import annotations`. Add import directly (not under `TYPE_CHECKING`):
```python
from call_bot.models.unitalk import HistoryCallEntry
```

- [ ] **Step 2: Wire in UnitalkProvider**

```python
# call_bot/providers/unitalk.py — update AnyOf

from call_bot.services.protocols import CallHistoryReader, CallInitiator

def unitalk_service(...) -> AnyOf[UnitalkService, CallInitiator, CallHistoryReader]:
```

- [ ] **Step 3: Run tests**

```bash
pytest tests/call_bot/providers/ -v -q
```

- [ ] **Step 4: Commit**

```bash
git add call_bot/services/protocols.py call_bot/providers/unitalk.py
git commit -m "feat: re-add CallHistoryReader protocol for refresh button"
```

---

### Task 2: Templates — btn_refresh + popup texts

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Test: `tests/call_bot/features/trainee/test_templates.py`

- [ ] **Step 1: Write failing tests**

```python
class TestRefreshTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_refresh(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.btn_refresh()
        finally:
            _lang_var.reset(token)
        assert "🔄" in result

    def test_refresh_too_early(self) -> None:
        text = ContactCardTemplates.refresh_too_early()
        assert "📞" in text

    def test_refresh_still_calling(self) -> None:
        text = ContactCardTemplates.refresh_still_calling()
        assert "📞" in text

    def test_refresh_api_error(self) -> None:
        text = ContactCardTemplates.refresh_api_error()
        assert "⚠️" in text
```

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement templates**

Add to `ContactCardTemplates` class, in the Buttons section:

```python
@staticmethod
def btn_refresh() -> str:
    return _t(ru="🔄 Обновить", uz="🔄 Yangilash")

@staticmethod
def refresh_too_early() -> str:
    return _t(
        ru="📞 Подождите, звонок ещё идёт",
        uz="📞 Kuting, qo'ng'iroq davom etmoqda",
    )

@staticmethod
def refresh_still_calling() -> str:
    return _t(
        ru="📞 Звонок ещё идёт",
        uz="📞 Qo'ng'iroq hali davom etmoqda",
    )

@staticmethod
def refresh_api_error() -> str:
    return _t(
        ru="⚠️ Ошибка на стороне телефонии, попробуйте через минуту",
        uz="⚠️ Telefoniya xatosi, bir daqiqadan so'ng urinib ko'ring",
    )
```

- [ ] **Step 4: Run tests to verify they pass**

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py tests/call_bot/features/trainee/test_templates.py
git commit -m "feat(templates): add refresh button + popup texts"
```

---

### Task 3: Render — 🔄 button + show_call changes

**Files:**
- Modify: `call_bot/features/trainee/render.py`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Write failing tests for 🔄 button**

```python
class TestBuildCardKeyboardRefresh:
    def test_calling_state_has_refresh_button(self) -> None:
        flags: CardFlags = {
            "show_call": False,
            "is_calling": True,
            "show_back": False,
            "has_result": False,
            "result_text": None,
            "calling_text": None,
        }
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 1
        assert "🔄" in buttons[0].text
        assert "refresh" in buttons[0].callback_data

    def test_non_calling_state_no_refresh_button(self) -> None:
        flags: CardFlags = {
            "show_call": True,
            "is_calling": False,
            "show_back": True,
            "has_result": False,
            "result_text": None,
            "calling_text": None,
        }
        kb = build_card_keyboard(42, flags)
        all_texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert not any("🔄" in t for t in all_texts)
```

- [ ] **Step 2: Write failing tests for show_call changes**

```python
class TestShowCallChanges:
    def test_nomoney_now_shows_call_button(self) -> None:
        state = ContactState(result=CallResult.NOMONEY, cause=16)
        _, flags = format_card_text(
            **_default_card_kwargs(), state=state,
        )
        assert flags["show_call"] is True

    def test_sip_not_found_now_shows_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        _, flags = format_card_text(
            **_default_card_kwargs(), state=state,
        )
        assert flags["show_call"] is True

    def test_fail_1_still_no_call_button(self) -> None:
        state = ContactState(result=CallResult.FAIL, cause=1)
        _, flags = format_card_text(
            **_default_card_kwargs(), state=state,
        )
        assert flags["show_call"] is False
```

- [ ] **Step 3: Run tests to verify they fail**

- [ ] **Step 4: Implement render changes**

1. Add 🔄 button to `build_card_keyboard()` — between show_call and show_back blocks:
```python
if flags.get("is_calling"):
    rows.append(
        [
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_refresh(),
                callback_data=TraineeAction(
                    action="refresh", contact_id=contact_id
                ).pack(),
            )
        ]
    )
```

2. Remove `("NOMONEY", 16)` from `_NO_CALL_COMBOS`:
```python
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset({
    ("ANSWER", 16),
    ("FAIL", 1),
})
```

3. Remove `CallError.SIP_NOT_FOUND` from error no-call tuple:
```python
show_call = state.before_call_error != CallError.WRONG_PHONE
```

- [ ] **Step 5: Update existing tests that break**

- `test_result_nomoney_no_call_button` → rename to `test_result_nomoney_shows_call_button`, assert `True`
- `test_sip_not_found_no_call_button` → rename, assert `show_call is True`
- `test_calling_state_no_buttons` → now expects 1 button (🔄)
- Parametrized `test_show_call_by_composite_key` NOMONEY row: change `False` → `True`
- `TestPreCallErrorShowCall.test_sip_not_found_no_call_button` → rename, assert `show_call is True`

- [ ] **Step 6: Run ALL render tests**

```bash
pytest tests/call_bot/features/trainee/test_render.py -v
```

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/render.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat(render): add 🔄 button in CALLING + NOMONEY/SIP_NOT_FOUND show_call=True"
```

---

### Task 4: Handler — on_refresh

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`
- Modify: `call_bot/features/trainee/callbacks.py` (docstring only)
- Test: `tests/call_bot/features/trainee/test_card_refresh.py`

- [ ] **Step 1: Write handler tests**

Create `tests/call_bot/features/trainee/test_card_refresh.py`. Tests use the project's `MockTelegramBot` pattern — read `tests/call_bot/features/trainee/conftest.py` and existing handler tests for fixtures (`dp`, `holder: MockHolder`).

Test cases (each a separate test method):

1. **test_refresh_too_early** — `started_at` = 5 sec ago → popup "Подождите", card unchanged
2. **test_refresh_result_found** — history returns final NOANSWER → card re-renders with result, no 🔄
3. **test_refresh_call_lost** — history returns empty → card re-renders INITIAL with 📞
4. **test_refresh_still_calling** — history returns non-final (state=null) → popup "ещё идёт"
5. **test_refresh_api_error** — history raises `UnitalkError` → popup "Сбой телефонии"

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement on_refresh handler**

Add to `create_card_router()` in `card.py`:

```python
@router.callback_query(TraineeAction.filter(F.action == "refresh"))
@inject
async def on_refresh(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    call_state: FromDishka[RedisCallState],
    call_history: FromDishka[CallHistoryReader],
    card_fetcher: FromDishka[CardDataFetcher],
    session: FromDishka[RedisTraineeSession],
) -> None:
    """Refresh call status — manual History API check."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id

    state = await call_state.get_state(telegram_id, contact_id)

    # Not in CALLING state (or already has result) — ignore
    if state.started_at is None or state.result is not None:
        await callback.answer()
        return

    # Too early — popup
    now = time.time()
    if now - state.started_at < 15:
        await callback.answer(
            ContactCardTemplates.refresh_too_early(), show_alert=True,
        )
        return

    # Query Unitalk History API
    phone = state.phone
    if not phone:
        logger.error("refresh_no_phone", contact_id=contact_id)
        await callback.answer()
        return

    # Build time window with ±1h safety margin (Unitalk timezone unknown)
    started = datetime.fromtimestamp(state.started_at, tz=timezone.utc)
    date_from = (started - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    date_to = (datetime.now(tz=timezone.utc) + timedelta(hours=1)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    try:
        entries = await call_history.get_call_history(
            phone=phone, date_from=date_from, date_to=date_to,
        )
    except (UnitalkError, httpx.HTTPStatusError):
        logger.exception("history_check_failed", contact_id=contact_id)
        await callback.answer(
            ContactCardTemplates.refresh_api_error(), show_alert=True,
        )
        return

    # Filter by phone — exactPhone param does NOT work in Unitalk API
    # DB stores E.164 (+998...), Unitalk returns without plus (998...)
    phone_stripped = phone.lstrip("+")
    my_entries = [e for e in entries if phone_stripped in e.to]

    # Find final entry (newest first — Unitalk returns descending by id)
    final = None
    for entry in my_entries:
        if entry.state is not None and entry.seconds_full_time > 0:
            final = entry
            break

    if final is not None:
        # Result found — store and re-render
        assert final.state is not None  # guaranteed by finality check
        await call_state.set_result(
            telegram_id, contact_id,
            final.state, final.seconds_talk,
            cause=final.cause,
        )
        logger.info(
            "refresh_result_found",
            contact_id=contact_id,
            state=final.state,
            cause=final.cause,
        )
    elif my_entries:
        # Call still in progress
        await callback.answer(
            ContactCardTemplates.refresh_still_calling(), show_alert=True,
        )
        return
    else:
        # No entries for this phone — call lost
        await call_state.clear_calling(telegram_id, contact_id)
        logger.warning(
            "call_lost",
            contact_id=contact_id,
            phone=phone,
        )

    # Re-render card
    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    _lang_var.set(data.call_state.lang)
    await render_card(callback.bot, telegram_id, data, session)
    await callback.answer()
```

Add imports at top of `card.py`:
```python
from datetime import datetime, timezone

import httpx

from call_bot.errors import UnitalkError
from call_bot.services.protocols import CallHistoryReader, CallInitiator, CardDataFetcher
from libs.i18n import _lang_var
```

- [ ] **Step 4: Update callbacks.py docstring**

Change: `Actions: understood, contact, call, back, new_batch`
To: `Actions: understood, contact, call, refresh, back, new_batch`

- [ ] **Step 5: Run ALL tests**

```bash
pytest tests/call_bot/features/trainee/ -v
```

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py call_bot/features/trainee/callbacks.py tests/call_bot/features/trainee/test_card_refresh.py
git commit -m "feat(handler): add on_refresh — manual call status check via History API"
```

---

### Task 5: Update scenario tests + docs

**Files:**
- Modify: `tests/call_bot/scenarios/test_manager_flow.py` — update any tests broken by show_call changes
- Modify: `docs/call/trainee/call.md` — add 🔄 to CALLING state

- [ ] **Step 1: Run scenario tests, fix breakages**

```bash
pytest tests/call_bot/scenarios/ -v
```

Fix `test_call_error_sip_not_found_hides_call_button` → now show_call=True, rename to `test_call_error_sip_not_found_shows_call_button`.

- [ ] **Step 2: Update call.md**

CALLING state: add `[🔄 Обновить]` button. NOMONEY/SIP_NOT_FOUND: show_call=True.

- [ ] **Step 3: Run full test suite**

```bash
pytest tests/ -q --ignore=tests/call_bot/test_integration_smoke.py
```

- [ ] **Step 4: Commit**

```bash
git add tests/call_bot/scenarios/ docs/call/trainee/call.md
git commit -m "fix(tests): update scenarios for show_call changes + update call.md"
```

---

## Post-Implementation

Full cycle: `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`

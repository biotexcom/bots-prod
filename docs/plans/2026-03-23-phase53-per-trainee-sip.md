# Phase 53: Per-Trainee SIP Line
## Goal
Each trainee calls through their own SIP line (entered by manager during add_trainee), instead of the global `settings.call.sip_line`. Backward compatible: if trainee has no `sip_line`, fall back to global setting.
## Current State
- `settings.call.sip_line` (one global "10884") → all trainees share it
- SIP line owner must be online in Unitalk for calls to work
- Manager enters trainee in 5 steps: get_id → get_passport → get_pseudonym → get_email → get_password (upsert)
- `on_call`/`on_retry` in `card.py` read `settings.call.sip_line`
- `ManagerAccessMiddleware` injects `data["trainee"]` (Manager object) into all trainee handler kwargs
## Design Decisions
**SIP source for call:** Explicit `FromDishka[ManagerAuthChecker]` DB lookup in `on_call`/`on_retry`. Cannot use `data["trainee"]` from middleware — `ManagerAccessMiddleware` skips DB for CallbackQuery (middleware.md #6). No need to change `CardData` or `TraineeCardService`.
**Fallback:** `trainee.sip_line or settings.call.sip_line` in `on_call`/`on_retry`. Existing trainees without SIP keep working via global fallback.
**New step placement:** After password (step 6, last). Upsert moves from `get_password.py` to `get_sip.py`.
**Validation:** `text.isascii() and text.isdigit() and 3 <= len(text) <= 10`. ASCII-only to match DB CHECK regex `^\d{3,10}$` (Python `isdigit()` alone accepts Unicode digits). If Unitalk SIP is invalid, trainee gets "Sip not found" error at call time — manager can re-enter via topic menu.
## Changes
### 1. Migration — add `sip_line` column
**New file:** `supabase/migrations/20260323110000_add_manager_sip_line.sql`
```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text;
ALTER TABLE public.managers ADD CONSTRAINT managers_sip_line_format
    CHECK (sip_line IS NULL OR (sip_line ~ '^\d{3,10}$'));
```
Apply to both prod and test via `supabase db push`.
### 2. Manager model — add `sip_line` field
**File:** `libs/models/manager.py`
```python
sip_line: str | None = None  # after password field
```
### 3. TopicSG — add `waiting_sip` state
**File:** `call_bot/features/topic/states.py`
```python
waiting_sip = State()  # after waiting_password
```
### 4. Templates — new `get_sip.py`, update `get_password.py`
**New file:** `call_bot/features/topic/templates/get_sip.py`
```python
@dataclass(frozen=True, slots=True)
class GetSipTemplates:
    @staticmethod
    def ask_sip() -> str:
        return _t(ru="Введите SIP-номер стажёра (только цифры)", uz="Stajyor SIP raqamini kiriting (faqat raqamlar)")

    @staticmethod
    def invalid_sip() -> str:
        return _t(ru="⚠️ SIP должен содержать от 3 до 10 цифр", uz="⚠️ SIP 3 dan 10 gacha raqam bo'lishi kerak")

    @staticmethod
    def trainee_saved() -> str:
        return _t(ru="✅ Стажёр сохранён", uz="✅ Stajyor saqlandi")

    @staticmethod
    def send_text() -> str:
        return _t(ru="Введите текст", uz="Matn kiriting")
```
**File:** `call_bot/features/topic/templates/get_password.py`
- Remove `trainee_saved()` method (moves to `GetSipTemplates`)
**File:** `call_bot/features/topic/templates/__init__.py`
- Add `GetSipTemplates` re-export
### 5. Handler — new `get_sip.py` (step 6)
**New file:** `call_bot/features/topic/handlers/add_trainee/get_sip.py`
Pattern identical to `get_password.py`:
- FSM filter: `TopicSG.waiting_sip`
- Validate: `text.isascii() and text.isdigit() and 3 <= len(text) <= 10` (ASCII-only to match DB CHECK regex `^\d{3,10}$`)
- On invalid: reply with `GetSipTemplates.invalid_sip()`, return
- On valid: read ALL FSM data (`telegram_id`, `real_name`, `pseudonym`, `email`, `password`)
- Upsert manager with all fields + `"sip_line": text`
- Log `trainee_saved`
- Reply `GetSipTemplates.trainee_saved()`
- `state.set_state(None)` — clear FSM
- DI: `ManagerBulkWriter` (moved from get_password)
### 6. Handler — update `get_password.py` (step 5)
**File:** `call_bot/features/topic/handlers/add_trainee/get_password.py`
**Before:** validates → reads FSM → upsert → trainee_saved → clear state
**After:** validates → save to FSM → ask SIP → transition
Changes:
- Remove `ManagerBulkWriter` import and DI param
- After validation: `await state.update_data(password=text)`
- Send `GetSipTemplates.ask_sip()` (import from get_sip templates)
- `await state.set_state(TopicSG.waiting_sip)`
- Remove upsert, trainee_saved, state clear
### 7. Router — include get_sip
**File:** `call_bot/features/topic/handlers/add_trainee/__init__.py`
```python
from call_bot.features.topic.handlers.add_trainee.get_sip import (
    create_router as create_sip_router,
)
# In create_router():
router.include_router(create_sip_router())  # after password router
```
### 8. Content filter — add `waiting_sip` rule
**File:** `call_bot/features/topic/__init__.py`
Add to `fsm_states` list:
```python
TopicSG.waiting_sip,
```
Add to `rules` list:
```python
ContentRule(frozenset({"text"}), GetSipTemplates.send_text()),
```
Add `GetSipTemplates` import at top.
### 9. Card handlers — per-trainee SIP
**File:** `call_bot/features/trainee/handlers/card.py`
**Why not `data["trainee"]` from middleware:** `ManagerAccessMiddleware` does NOT load Manager for CallbackQuery (line 86-94 — passes through without DB query). `on_call`/`on_retry` are callback handlers → `data["trainee"]` is empty.
**`on_call`:**
- Add param: `manager_reader: FromDishka[ManagerAuthChecker]` (explicit DB lookup via DI protocol)
- After getting `telegram_id`: `manager = await manager_reader.get_by_telegram_id(telegram_id)`
- Change: `sip_line=settings.call.sip_line` → `sip_line=(manager.sip_line if manager else None) or settings.call.sip_line`
- Add import: `from libs.repositories.protocols import ManagerAuthChecker`
**`on_retry`:**
- Same changes as `on_call`
Both handlers keep `settings: FromDishka[Settings]` for fallback (when trainee has no sip_line).
### 10. Tests
**New tests:**
- `tests/call_bot/features/topic/handlers/test_get_sip.py` — validation (too short, too long, non-digit, valid), upsert called with sip_line, FSM cleared, trainee_saved sent
**Updated tests:**
- `tests/call_bot/features/topic/handlers/test_get_password.py` (if exists) — no longer does upsert, transitions to `waiting_sip`
- `tests/call_bot/features/trainee/test_card_handlers.py` — on_call/on_retry call `manager_reader.get_by_telegram_id()`, use `manager.sip_line` with fallback to `settings.call.sip_line` when None, test double-None case (both None → SIP_NOT_FOUND)
- `tests/call_bot/scenarios/test_topic_flow.py` — add sip_line step to add_trainee scenario
- `tests/conftest.py` — `make_manager()` helper gets `sip_line` param
- `tests/libs/models/test_manager.py` — test `sip_line` field
### 11. Apply migration
After code committed:
1. `supabase db push` to prod (linked)
2. `supabase link --project-ref plpqbgemyfpusdkcttjp` + `supabase db push` to test
3. `supabase link --project-ref fwpjgiqcytjurpjjhdzx` (re-link to prod)
## File Summary
| Action | File |
|--------|------|
| **New** | `supabase/migrations/20260323110000_add_manager_sip_line.sql` |
| **New** | `call_bot/features/topic/handlers/add_trainee/get_sip.py` |
| **New** | `call_bot/features/topic/templates/get_sip.py` |
| **New** | `tests/call_bot/features/topic/handlers/test_get_sip.py` |
| Edit | `libs/models/manager.py` — add `sip_line` field |
| Edit | `call_bot/features/topic/states.py` — add `waiting_sip` |
| Edit | `call_bot/features/topic/handlers/add_trainee/__init__.py` — include get_sip router |
| Edit | `call_bot/features/topic/handlers/add_trainee/get_password.py` — remove upsert, transition to waiting_sip |
| Edit | `call_bot/features/topic/templates/get_password.py` — remove `trainee_saved()` |
| Edit | `call_bot/features/topic/templates/__init__.py` — re-export `GetSipTemplates` |
| Edit | `call_bot/features/topic/__init__.py` — add waiting_sip content filter rule |
| Edit | `call_bot/features/trainee/handlers/card.py` — `trainee.sip_line` with fallback |
| Edit | `tests/conftest.py` — `make_manager()` + `sip_line` |
| Edit | Various test files |
## Rules to Update After
- `project-structure.md` — new files (get_sip handler/templates)
- `handlers.md` — add_trainee now 6 steps
- `topic-handlers.md` — step 6: get_sip
- `development-plan.md` — Phase 53 done

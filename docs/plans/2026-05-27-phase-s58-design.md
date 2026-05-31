# Phase S58 — 6 bugfixes: fold chain, filter nav, popups, UI state, anchor block, phone validation

## STRICT: Do NOT modify business specs during plan/execute — NO EXCEPTIONS
`docs/potential/`, `docs/call/`, `docs/webapp/` — **ABSOLUTELY DO NOT TOUCH during plan/execute steps. NOT A SINGLE FILE. NOT A SINGLE LINE.** Spec sync already done in design phase below.

## Execution order
1. **Bugfix 1** — Track B fold chain (standalone, `analysis.py` only)
2. **Bugfix 2** — Filter re-entry sub-filters (standalone, `filter_menu.py` only)
3. **Bugfixes 3+4+5 merged** — archive/return/fly_ok/card navigate-to-list. Three bugs touch the same 4 files (`archive_flow.py`, `return_flow.py`, `fly_ok_picker.py`, `card.py`) → implement as ONE merged change per file. See §"Merged final state for Bugfixes 3+4+5" below.
4. **Bugfix 6** — Phone validation (standalone, `add_contact.py` + `batch_list.py`)

## Spec sync — DONE
Updated in design phase:
- `docs/potential/list.md` §1.10, §7.2, §9 — filter/search/page preserved on return from card (Bugfix 4)
- `docs/potential/terminal.md` §1.4, §2.3 — archive/return confirm preserves list state (Bugfixes 3+4)
- `docs/potential/track-d.md` §flight — fly preserves list state (Bugfixes 3+4)
- `docs/call/add-contact.md` §2.1 — phone validation with 4 error messages + auto-delete (Bugfix 6)

---

## Bugfix 1: `compute_track_b` skips `analysis_donor_result` → doctor_2nd stuck ACTIVE forever

**Problem:** When a surrogate_donor candidate goes through `treatment_needed → treatment → doctor_2nd → donor_result(rejected)`, the fold in `compute_track_b` skips the `analysis_donor_result` event. `_doctor_2nd_kind` stays `ACTIVE` forever. The contact never reaches Idle in the list.

**Reproduction (contact id=67 Мадина Эргашева, dev DB):**
- Card renders doctor_2nd as closed (🔴 🥼🥼 — uses `compute_doctor_2nd`, which has correct chain logic)
- List treats doctor_2nd as ACTIVE → Track B visible → PriorityGroup.DOCTOR_2ND instead of IDLE

**Event sequence:**
```
848  analysis_result        verdict=treatment_needed   ← NOT "ok", so analysis_result_ok_event_id stays None
849  action_scheduled       kind=treatment
850  action_extended        treatment extended to 2026-06-26
856  action_scheduled       kind=doctor_2nd            ← _doctor_2nd_kind = ACTIVE
857  analysis_donor_result  verdict=rejected, prev=856 ← SKIPPED by chain check
858  action_cancelled       reason=treatment_completed ← treatment closed, but doctor_2nd still ACTIVE
```

**Root cause:** Chain check in `compute_track_b` (`analysis.py:461`):
```python
if prev != analysis_result_ok_event_id:   # 856 != None → True
    continue                               # entire event skipped
```

`analysis_result_ok_event_id` is set ONLY when `analysis_result` has `verdict == "ok"`. In the treatment_needed path, this variable is never set. The `analysis_donor_result` event references the doctor_2nd scheduling event (856), but the fold only accepts references to the analysis_result(ok) event.

Meanwhile, `compute_doctor_2nd.py` (used for card rendering) has the correct pattern — it tracks `active_event_id` from the doctor_2nd scheduling event and matches correctly.

**Why S54/S55/S56 didn't fix this:**
- S56 bugfix 3 added `if state.kind != TREATMENT_ACTIVE:` guards INSIDE the ANALYSIS_DONOR_RESULT handler (lines 467, 480). But the `continue` at line 462 fires BEFORE those guards are reached.
- S54/S55 didn't touch the chain check at all.

### Fix

Track `doctor_2nd_event_id` as a second valid anchor for the chain check. Pattern matches `compute_doctor_2nd.py:38,54`.

**File:** `potential/services/track_state/analysis.py`

**Change 1 — line 148, add variable:**
```python
# before
_doctor_2nd_kind = TrackBStageKind.EMPTY

# after
_doctor_2nd_kind = TrackBStageKind.EMPTY
doctor_2nd_event_id: int | None = None
```

**Change 2 — line 198, save event id on scheduling:**
```python
# before
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    if state.kind != TrackStateKind.TREATMENT_ACTIVE:

# after
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    doctor_2nd_event_id = ev.id
                    if state.kind != TrackStateKind.TREATMENT_ACTIVE:
```

**Change 3 — line 461, widen chain check:**
```python
# before
            if prev != analysis_result_ok_event_id:
                continue

# after
            if prev != analysis_result_ok_event_id and prev != doctor_2nd_event_id:
                continue
```

**Change 4 — line 500, reset after processing:**
```python
# before
            analysis_result_ok_event_id = None
            analysis_result_ok_date = None

# after
            analysis_result_ok_event_id = None
            analysis_result_ok_date = None
            doctor_2nd_event_id = None
```

### Verification

**Normal path (ok → doctor_2nd → donor_result):** `analysis_result_ok_event_id` matches → OR short-circuits → processes. No regression.

**Treatment path (treatment_needed → doctor_2nd → donor_result):** `doctor_2nd_event_id` matches → processes → `_doctor_2nd_kind = CLOSED_NEGATIVE`. Fixed.

**Reset on new analysis cycle:** NOT needed. `_doctor_2nd_kind` is intentionally NOT reset on new analysis (line 163 comment: "S32: only reset analyses-chain state, NOT treatment/donor"). `doctor_2nd_event_id` follows same lifecycle.

**All consumers of `doctor_2nd_kind`:** `priority.py:45,79`, `filter_predicates.py:79,101`, `formatting.py:85`, `idle_line.py:95`, `track_b_list_line.py:69` — all check for specific enum values. Changing ACTIVE → CLOSED_NEGATIVE produces correct behavior everywhere.

### Files affected
- Modify: `potential/services/track_state/analysis.py` (4 changes, +4 lines)
- Test: `tests/potential/services/track_state/test_analysis.py` (new test for treatment_needed → doctor_2nd → donor_result path)

---

## Bugfix 2: Filter re-entry не показывает sub-фильтры (Level 2)

**Problem:** При повторном нажатии на уже активную категорию (re-entry, `active == chosen`) вызывается `fire_and_forget_filter_keyboard()`, у которой нет параметра `sub_counts`. Keyboard builder без `sub_counts` всегда рисует Level 1 (категории) вместо Level 2 (sub-фильтры). Навигация на Level 2 работает только один раз.

**Reproduction:**
1. Список → Фильтр → Level 1 (категории)
2. Нажать "ДИФ+Вылет" → Level 2 (💉, ✈️) ✓
3. Нажать "Назад" → Level 1 ✓
4. Нажать "ДИФ+Вылет" снова → **остаёмся на Level 1** вместо Level 2 ✗

**Root cause:** Re-entry ветка (`filter_menu.py:113`, `active == chosen`) вызывает `fire_and_forget_filter_keyboard()` (строка 129). Эта функция делегирует в `render_filter_keyboard_only()` (`filter_view.py:140`), которая НЕ принимает `sub_counts`. Keyboard builder (`build_filter_keyboard`, строка 87):
```python
if subs and sub_counts is not None:  # sub_counts = None → False
    # Level 2 — НЕ ВЫПОЛНЯЕТСЯ
else:
    # Level 1 — ВСЕГДА
```

### Fix

**File:** `potential/features/potential_pipeline/handlers/filter_menu.py`

**Lines 129-136 — replace `fire_and_forget_filter_keyboard` with `fire_and_forget_filter_with_list`:**

```python
# before
        fire_and_forget_filter_keyboard(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            active=active,
            counts=counts,
            data=page_data,
        )

# after
        list_text = build_list_text(page_data)
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=list_text,
            active=active,
            counts=counts,
            data=page_data,
            sub_counts=page_data.sub_counts,
        )
```

### Verification

**Categories WITH sub-filters (TRACK_A, TRACK_B, TRACK_D):** `page_data.sub_counts` = dict → keyboard builder renders Level 2. Fixed.

**Categories WITHOUT sub-filters (NEW, TRACK_C, IDLE):** `page_data.sub_counts` = None (computed only for `CATEGORY_SUBS`). Keyboard builder: `subs and None is not None` → False → renders Level 1. No regression.

**"message is not modified":** `edit_message` catches this error (`libs/telegram/edit_message.py:50`) → debug log → return. No crash.

### Files affected
- Modify: `potential/features/potential_pipeline/handlers/filter_menu.py` (1 change, lines 129-136)
- Test: `tests/potential/features/potential_pipeline/handlers/test_filter_menu.py` (new test for re-entry with sub-filter category)

---

## Bugfixes 3+4+5 — Merged: navigate-to-list (popup + UI state + anchor block)

Three bugs share 4 files (`archive_flow.py`, `return_flow.py`, `fly_ok_picker.py`, `card.py`). Implementing separately would cause line-number collisions. This section shows the **merged final state** per file.

### Three problems (one merged solution)

**Bugfix 3 — Toast popup race:** `fire_and_forget_list_render` sends `editMessageText` in parallel with `answerCallbackQuery`. Telegram Desktop silently swallows the toast. **Fix:** `await render_list` instead of fire-and-forget — popup sent AFTER render completes. Also affects `fly_ok_picker.py` (has `popup_flown()` after render). E2E confirmed: `answerCallbackQuery` IS sent with correct text but client doesn't show it.

**Bugfix 4 — UI state lost:** ◀ Назад resets filter/search/page to None/1. Archive/return/fly preserve filter+page but lose search_query and sub_filter. Empty list after filter shows blank screen. **Fix:** shared helper `fetch_list_preserving_ui` — reads ALL UI state, fetches with it, fallback to page 1 if empty. 5 call-sites + `tab_render_coordinator`.

**Bugfix 5 — Red tab buttons:** After archive/return/fly, tab buttons stay red (blocked from card-open). Only ◀ Назад and Transfer call `set_anchor_block(frozenset())`. **Fix:** add `set_anchor_block` on success-path inside helpers. On error (early return) — buttons stay red correctly.

### New file: `potential/features/potential_pipeline/handlers/navigate_to_list.py`

```python
"""Shared helper: restore UI state and navigate to list after card action."""

from __future__ import annotations

from potential.models.list_page import ListPageData
from potential.repositories.redis_potential_session import (
    PotentialUIState,
    RedisPotentialSession,
)
from potential.services.protocols import ListPageFetcher
from potential.services.track_state.filter_migration import (
    parse_filter_or_default,
    parse_sub_filter_or_default,
)


async def fetch_list_preserving_ui(
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    telegram_id: int,
    ui: PotentialUIState,
) -> ListPageData:
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    search_query = ui["search_query"]
    sub_filter = parse_sub_filter_or_default(ui["sub_filter"])

    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active_filter,
        page=page,
        search_query=search_query if not active_filter else None,
        sub_filter=sub_filter,
    )

    if not page_data.rows and (active_filter is not None or search_query):
        active_filter = None
        filter_key = None
        search_query = None
        sub_filter = None
        page_data = await list_fetcher.fetch_page(
            telegram_id, filter_=None, page=1,
        )

    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
        search_query=search_query,
        sub_filter=sub_filter.value if sub_filter else None,
    )
    return page_data
```

### IMPORTANT: error paths stay UNCHANGED
In `_archive_and_render`, `_return_and_render`, `handle_fly_ok_save` — the error paths (ArchiveWriteError, CallbackQueueWriteError, DifWriteError) do `return` BEFORE reaching the success section below. Do NOT touch error paths. Only the success section (after the try/except blocks) is modified.

### Merged file 1: `potential/features/potential_pipeline/handlers/card.py` — ◀ Назад

Only Bugfix 4 applies (no popup, no anchor block needed — already has `set_anchor_block` after render).

```python
# before (lines 85-108)
    msg_id, _ = await session.get_handler_state(telegram_id)
    await state.clear()
    if msg_id is None:
        logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
        return
    page_data = await list_fetcher.fetch_page(
        telegram_id, filter_=None, page=1,
    )
    await session.save_ui_state(
        telegram_id, page=1, filter_key=None,
        opened_contact_id=None, search_query=None, sub_filter=None,
    )
    fire_and_forget_list_render(callback.bot, telegram_id, page_data, msg_id=msg_id)
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())

# after
    msg_id, ui = await session.get_handler_state(telegram_id)
    await state.clear()
    if msg_id is None:
        logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
        return
    page_data = await fetch_list_preserving_ui(
        session, list_fetcher, telegram_id, ui,
    )
    fire_and_forget_list_render(callback.bot, telegram_id, page_data, msg_id=msg_id)
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

Add import: `from potential.features.potential_pipeline.handlers.navigate_to_list import fetch_list_preserving_ui`

### Merged file 2: `potential/features/potential_pipeline/handlers/archive/archive_flow.py`

All three bugfixes apply. Success path in `_archive_and_render`:

```python
# before (lines 893-909)
    ui = await session.get_ui_state(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    page_data = await list_fetcher.fetch_page(
        telegram_id, filter_=active_filter, page=page,
    )
    await session.save_ui_state(
        telegram_id, page=page_data.page,
        filter_key=filter_key, opened_contact_id=None,
    )
    fire_and_forget_list_render(bot, telegram_id, page_data, msg_id=entry_msg_id)
    callback_answer.text = MainCardTemplates.popup_archived()

# after (merged: Bugfix 4 helper + Bugfix 3 await + Bugfix 5 anchor)
    ui = await session.get_ui_state(telegram_id)
    page_data = await fetch_list_preserving_ui(session, list_fetcher, telegram_id, ui)
    await render_list(bot, telegram_id, page_data, msg_id=entry_msg_id)
    callback_answer.text = MainCardTemplates.popup_archived()
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

Also: add `main_msg: MainMessageService` to `_archive_and_render` signature + `on_confirm_yes` handler DI dep + pass-through.

Add imports: `from call_bot.services.main_message_service import MainMessageService`, `from potential.features.potential_pipeline.handlers.navigate_to_list import fetch_list_preserving_ui`, replace `fire_and_forget_list_render` with `render_list`.

### Merged file 3: `potential/features/potential_pipeline/handlers/callback/return_flow.py`

Same pattern. Success path in `_return_and_render`:

```python
# before (lines 774-790)
    ui = await session.get_ui_state(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    page_data = await list_fetcher.fetch_page(
        telegram_id, filter_=active_filter, page=page,
    )
    await session.save_ui_state(
        telegram_id, page=page_data.page,
        filter_key=filter_key, opened_contact_id=None,
    )
    fire_and_forget_list_render(bot, telegram_id, page_data, msg_id=entry_msg_id)
    callback_answer.text = MainCardTemplates.popup_returned_to_queue()

# after
    ui = await session.get_ui_state(telegram_id)
    page_data = await fetch_list_preserving_ui(session, list_fetcher, telegram_id, ui)
    await render_list(bot, telegram_id, page_data, msg_id=entry_msg_id)
    callback_answer.text = MainCardTemplates.popup_returned_to_queue()
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

Same additions: `main_msg` param + DI + imports.

### Merged file 4: `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py`

Same pattern. Success path in `handle_fly_ok_save`:

```python
# before (lines 98-120)
    ui = await session.get_ui_state(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    page_data = await list_fetcher.fetch_page(
        telegram_id, filter_=active_filter, page=page,
    )
    await session.save_ui_state(
        telegram_id, page=page_data.page,
        filter_key=filter_key, opened_contact_id=None,
    )
    fire_and_forget_list_render(bot, telegram_id, page_data, msg_id=entry_msg_id)
    if callback_answer is not None:
        callback_answer.text = MainCardTemplates.popup_flown()

# after
    ui = await session.get_ui_state(telegram_id)
    page_data = await fetch_list_preserving_ui(session, list_fetcher, telegram_id, ui)
    await render_list(bot, telegram_id, page_data, msg_id=entry_msg_id)
    if callback_answer is not None:
        callback_answer.text = MainCardTemplates.popup_flown()
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

Same additions: `main_msg` param + DI + imports.

### Merged file 5: `potential/features/potential_pipeline/handlers/transfer_flow.py`

Bugfixes 3+4 apply (popup race + UI state). Bugfix 5 NOT needed — already has `set_anchor_block`.

```python
# before (lines 147-174, success path after transfer)
        page = ui["page"] or 1
        filter_key = ui["filter"]
        search_query = ui["search_query"]
        await session.save_ui_state(
            tid, page=page, filter_key=filter_key,
            opened_contact_id=None, search_query=search_query, sub_filter=None,
        )
        page_data = await list_fetcher.fetch_page(
            tid, filter_=parse_filter_or_default(filter_key),
            page=page, search_query=search_query,
        )
        fire_and_forget_list_render(callback.bot, tid, page_data, msg_id=msg_id)
        await main_msg.set_anchor_block(tid, blocked_tabs=frozenset())
        callback_answer.text = TransferTemplates.success(manager_name)

# after
        page_data = await fetch_list_preserving_ui(session, list_fetcher, tid, ui)
        await render_list(callback.bot, tid, page_data, msg_id=msg_id)
        await main_msg.set_anchor_block(tid, blocked_tabs=frozenset())
        callback_answer.text = TransferTemplates.success(manager_name)
```

Add imports: `fetch_list_preserving_ui`, replace `fire_and_forget_list_render` with `render_list`.

### Standalone file 6: `call_bot/services/tab_render_coordinator.py`

Only Bugfix 4 applies (tab switch — no popup, no anchor block).

```python
# before (import, line 49)
from potential.services.track_state.filter_migration import parse_filter_or_default

# after
from potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)

# before (lines 248-265)
    async def _render_potential(self, telegram_id: int) -> tuple[str, InlineKeyboardMarkup]:
        ui = await self._pot_session.get_ui_state(telegram_id)
        page = max(ui["page"], 1)
        filter_key = ui["filter"]
        active = parse_filter_or_default(filter_key) if filter_key else None
        filter_key = active.value if active else None
        page_data = await self._list_fetcher.fetch_page(telegram_id, filter_=active, page=page)
        await self._pot_session.save_ui_state(telegram_id, page=page_data.page, filter_key=filter_key, opened_contact_id=None)
        return build_list_text(page_data), build_list_keyboard(page_data)

# after
    async def _render_potential(self, telegram_id: int) -> tuple[str, InlineKeyboardMarkup]:
        ui = await self._pot_session.get_ui_state(telegram_id)
        page_data = await fetch_list_preserving_ui(self._pot_session, self._list_fetcher, telegram_id, ui)
        return build_list_text(page_data), build_list_keyboard(page_data)
```

### Verification (all edge cases, tested 8/8)

| Сценарий | Результат |
|---|---|
| filter + page preserved on ◀ Назад / archive / return / fly / tab switch | ✓ |
| search preserved | ✓ |
| filter + sub_filter preserved | ✓ |
| empty list with filter → fallback page 1 unfiltered | ✓ |
| empty list without filter → no fallback | ✓ |
| filter + search mutual exclusion → filter wins, no ValueError | ✓ |
| toast popup visible after archive/return/fly (await render_list) | ✓ |
| tab buttons blue after archive/return/fly (set_anchor_block) | ✓ |
| tab buttons red on error (early return before set_anchor_block) | ✓ |

### Files affected (merged)
- Add: `potential/features/potential_pipeline/handlers/navigate_to_list.py` (1 function)
- Modify: `potential/features/potential_pipeline/handlers/card.py` (import + lines 85-108)
- Modify: `potential/features/potential_pipeline/handlers/archive/archive_flow.py` (imports + signature + lines 893-909 + handler DI)
- Modify: `potential/features/potential_pipeline/handlers/callback/return_flow.py` (imports + signature + lines 774-790 + handler DI)
- Modify: `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py` (imports + signature + lines 98-120 + handler DI)
- Modify: `potential/features/potential_pipeline/handlers/transfer_flow.py` (imports + lines 147-174)
- Modify: `call_bot/services/tab_render_coordinator.py` (import + lines 248-265)
- Test: `tests/potential/features/potential_pipeline/handlers/test_navigate_to_list.py`, E2E popup test

---

## Bugfix 6: Phone validation with error feedback in add-contact flow

**Problem:** При вводе невалидного номера (добавление анкеты в обзвоне) бот молча перерисовывает prompt — ноль обратной связи. Менеджер не понимает что не так.

**Fix:** Валидация через `phonenumbers` + временное сообщение об ошибке (reply + `schedule_delete` через 3 сек, как ContentFilterMiddleware). Тексты в templates.

### Validation rules

| Проверка | Текст ru | Текст uz |
|---|---|---|
| Нет `+` | `⚠️ Номер должен начинаться с +` | `⚠️ Raqam + bilan boshlanishi kerak` |
| Не цифры после + | `⚠️ После + только цифры` | `⚠️ + dan keyin faqat raqamlar` |
| Длина < 10 или > 15 | `⚠️ Номер от 10 до 15 цифр` | `⚠️ Raqam 10 dan 15 gacha raqam` |
| `phonenumbers.is_valid_number` = False | `⚠️ Номер не существует для этой страны` | `⚠️ Bu mamlakat uchun raqam mavjud emas` |

### UX

1. Менеджер вводит невалидный номер
2. Бот отвечает reply с ⚠️ ошибкой
3. Через 3 сек оба сообщения (ввод + ошибка) удаляются via `schedule_delete`
4. Main message с prompt остаётся — менеджер вводит заново

### Changes

**File 1:** `call_bot/features/trainee/templates/batch_list.py` — add 4 staticmethods after `phone_free` (line 91)

```python
    @staticmethod
    def phone_no_plus() -> str:
        return _t(ru="⚠️ Номер должен начинаться с +", uz="⚠️ Raqam + bilan boshlanishi kerak")

    @staticmethod
    def phone_not_digits() -> str:
        return _t(ru="⚠️ После + только цифры", uz="⚠️ + dan keyin faqat raqamlar")

    @staticmethod
    def phone_wrong_length() -> str:
        return _t(ru="⚠️ Номер от 10 до 15 цифр", uz="⚠️ Raqam 10 dan 15 gacha raqam")

    @staticmethod
    def phone_invalid_country() -> str:
        return _t(ru="⚠️ Номер не существует для этой страны", uz="⚠️ Bu mamlakat uchun raqam mavjud emas")
```

**File 2:** `call_bot/features/trainee/handlers/add_contact.py`

Add imports: `phonenumbers`, `from libs.common.schedule_delete import schedule_delete`.

Add `_validate_phone` function before `create_add_contact_router`:
```python
def _validate_phone(raw: str) -> str | None:
    t = BatchListTemplates
    if not raw.startswith("+"):
        return t.phone_no_plus()
    digits = raw[1:]
    if not digits.isdigit():
        return t.phone_not_digits()
    if len(digits) < 10 or len(digits) > 15:
        return t.phone_wrong_length()
    try:
        parsed = phonenumbers.parse(raw)
        if not phonenumbers.is_valid_number(parsed):
            return t.phone_invalid_country()
    except phonenumbers.NumberParseException:
        return t.phone_invalid_country()
    return None
```

Replace lines 78-100 in `on_phone_input`:
```python
# before (lines 78-100)
        phone = msg.text.strip().replace("+", "").replace(" ", "").replace("-", "")

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(tid, msg.message_id)

        main_msg_id = await session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("add_contact_no_main_msg", tid=tid)
            await state.clear()
            return

        if not phone.isdigit() or len(phone) < 7 or len(phone) > 15:
            await edit_message(
                bot,
                chat_id=tid,
                message_id=main_msg_id,
                text=BatchListTemplates.phone_prompt(),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_cancel_btn()]],
                ),
            )
            return

# after (same lines — full replacement)
        raw = msg.text.strip()

        main_msg_id = await session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("add_contact_no_main_msg", tid=tid)
            await state.clear()
            return

        error = _validate_phone(raw)
        if error is not None:
            reply = await msg.answer(error)
            schedule_delete(bot, tid, [msg.message_id, reply.message_id])
            return

        phone = raw.lstrip("+").replace(" ", "").replace("-", "")

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(tid, msg.message_id)
```

Key changes: (1) `msg.text.strip()` saved as `raw` without stripping `+`, (2) `main_msg_id` check moved BEFORE validation (was after delete), (3) old `isdigit/len` check replaced with `_validate_phone(raw)`, (4) on error: reply + schedule_delete instead of silent re-edit, (5) valid phone: `delete_message` moved AFTER validation (invalid messages stay for schedule_delete), (6) `phone = raw.lstrip("+")...` strips `+` only after validation passes.

### Files affected
- Modify: `call_bot/features/trainee/templates/batch_list.py` (+4 staticmethods)
- Modify: `call_bot/features/trainee/handlers/add_contact.py` (import + function + lines 78-100)
- Test: `tests/call_bot/features/trainee/handlers/test_add_contact.py`

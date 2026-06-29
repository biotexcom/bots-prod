# Phase S37 — Tab switch: preserve Potential card + reset FSM on tab change

## Problem
When a trainee switches tabs mid-flow, the flow **hangs forever**:
1. Trainee opens a card in Потенциальные, starts a flow (e.g. text input for period reschedule)
2. FSM enters `waiting_input` state, main message shows flow keyboard (input prompt + CANCEL)
3. Trainee clicks "📞 Обзвон" tab → main message is overwritten with call batch/card
4. FSM state `waiting_input` **stays in Redis** (tab switch handler has no `state.clear()`)
5. `opened_contact_id` is **set to None** in `_render_potential`
6. When trainee returns to Потенциальные → sees **list** (not the card she was on)
7. FSM is still `waiting_input` → ContentFilterMiddleware **blocks all messages** with "Используйте кнопки меню"
8. No CANCEL button visible (message was overwritten) → **dead end, no escape**
9. Only recovery: wait 7-day Redis TTL (`state_ttl=timedelta(days=7)`)

`/start` also does NOT clear FSM — no `state.clear()` in `handle_cmd_start`.

### What works today
- **Call state** — `RedisCallState` is fully independent. Switching tabs does NOT interrupt a call. Returning to Обзвон re-renders the card with current call status (ringing/answered/ended). This is correct behavior.
- **Call card** — `current_contact_id` persists in `RedisTraineeSession`. Returning to Обзвон re-fetches and re-renders the same card. This is correct behavior.

### What is broken
- **Potential card** — `opened_contact_id` is explicitly set to `None` on every tab switch to potential (`_render_potential` line 201-206 in `tab_render_coordinator.py`). Returning always shows list, never the card.
- **FSM state** — tab switch handler does NOT touch FSM. Any active flow (text input, date picker, preconfirm) hangs. ContentFilterMiddleware blocks messages based on the stale FSM state.
- **`/start`** — does NOT clear FSM. Not a recovery path.

## Solution — two changes

### Change 1: Preserve `opened_contact_id` on tab switch
**File:** `call_bot/services/tab_render_coordinator.py`, method `_render_potential`

Current code (line 186-207):
```python
async def _render_potential(self, telegram_id: int) -> tuple[str, InlineKeyboardMarkup]:
    ui = await self._pot_session.get_ui_state(telegram_id)
    page = max(ui["page"], 1)
    filter_key = ui["filter"]
    active = parse_filter_or_default(filter_key) if filter_key else None
    filter_key = active.value if active else None
    page_data = await self._list_fetcher.fetch_page(
        telegram_id, filter_=active, page=page,
    )
    # Tab switch always shows LIST — clear opened_contact_id.
    await self._pot_session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,      # ← THIS IS THE PROBLEM
    )
    return build_list_text(page_data), build_list_keyboard(page_data)
```

**New behavior:**
- If `opened_contact_id` is set → fetch card, render card (same as Обзвон does for `current_contact_id`)
- If card fetch fails (contact deleted) → clear `opened_contact_id`, fall through to list
- If `opened_contact_id` is None → render list as before

### Change 2: Reset FSM on tab switch
**File:** `call_bot/features/trainee/handlers/tab_switch_callback.py`

Add `FSMContext` to handler, call `await state.clear()` BEFORE coordinator renders the new tab. This:
- Cancels any active flow (text input, date picker, preconfirm) as if trainee pressed CANCEL
- Resets ContentFilterMiddleware to `state=None` → messages blocked with generic "Используйте кнопки меню" (correct behavior — trainee should use buttons, not type)
- No partial data leaks — `state.clear()` wipes both state AND data

**Why `state.clear()` not `state.set_state(None)`:** `set_state(None)` keeps FSM data (contact_id, stashed LLM fields). `clear()` wipes everything — clean slate for the next tab. No orphan data accumulating.

### Change 3: Reset FSM on `/start`
**File:** `call_bot/features/trainee/handlers/start.py`

Add `FSMContext` to `handle_cmd_start`, call `await state.clear()` early (before batch operations). This makes `/start` a universal recovery path if anything goes wrong.

## Files affected
| File | Change |
|---|---|
| `call_bot/features/trainee/handlers/tab_switch_callback.py` | Add `state: FSMContext` param, call `state.clear()` before coordinator |
| `call_bot/services/tab_render_coordinator.py` | `_render_potential`: if `opened_contact_id` set → fetch+render card; else list. Add `CardFetcher` + `Settings` usage (already injected) |
| `call_bot/features/trainee/handlers/start.py` | Add `state: FSMContext` param, call `state.clear()` early |
| `tests/` | Tests for all three changes |

## Edge cases
1. **Tab switch during active SIP call** — unchanged, call continues. `state.clear()` only affects FSM, not `RedisCallState`.
2. **Tab switch during LLM processing** — LLM handler is async, runs inside `events_isolation`. If trainee clicks tab while LLM is processing, `events_isolation` queues the tab switch until LLM handler finishes. Then tab switch fires, clears FSM. LLM result is already written to FSM data — but `state.clear()` wipes it. Net effect: LLM result is lost, trainee must re-enter. This is correct — trainee chose to leave.
3. **Tab switch back → card was deleted** — same pattern as Обзвон: if card fetch fails, clear `opened_contact_id`, show list.
4. **Double tab switch (potential → obzvon → potential)** — first switch clears FSM + preserves `opened_contact_id`. Return to potential renders the saved card. Clean.
5. **`/start` during active flow** — `state.clear()` cancels flow, then `/start` proceeds normally. Clean slate.

## NOT in scope
- Resuming a flow after tab switch (i.e., showing the flow keyboard again). This is complex (would need to re-render the flow step from FSM data) and unnecessary — trainee clicked away, flow is cancelled.
- Changing Обзвон tab behavior — it already works correctly.

# Phase S60 — Block tab switching from 📞 Обзвон when not on list

## Problem

In 💎 Потенциальные, tab switching is blocked when trainee is on a card/flow — buttons turn red, popup «Сначала вернитесь на список». In 📞 Обзвон, there is NO such blocking — trainee can switch tabs from any state (card, call in progress, webapp, add contact). This is inconsistent and can cause state corruption.

## Current behavior

### 💎 Потенциальные (correct, reference implementation)

**Visual block:** when card opens → `set_anchor_block(blocked_tabs={"obzvon", "qa"})` → buttons red.
When returning to list → `set_anchor_block(blocked_tabs=frozenset())` → buttons blue.

**Hard block in coordinator** (`tab_render_coordinator.py:117-123`):
```python
if current == "potential" and target in ("obzvon", "qa"):
    ui = await self._pot_session.get_ui_state(telegram_id)
    if ui["opened_contact_id"] is not None:
        return SwitchResult(popup_text=tab_blocked_from_card_popup())
```

**Two-level defense:** red buttons (visual warning) + coordinator check (hard block even if UI bypassed).

### 📞 Обзвон (broken, no blocking)

No `set_anchor_block` calls anywhere in `call_bot/features/`. No coordinator check for `current == "obzvon"`. Buttons always blue. Switching always allowed.

## Required behavior

Same as 💎 Потенциальные: block tab switching when trainee is NOT on the list.

**Popup text:** same — `«Сначала вернитесь на список»` / `«Avval ro'yxatga qayting»` (already exists in `libs/templates/main_keyboard.py`).

**Button colors:** red (danger) when blocked, blue/green when allowed.

## States classification

### Allowed (can switch tabs)
- **Batch list with contacts** — normal state, contacts shown with [1][2][3][4] buttons
- **Empty batch** — no contacts, shows 🔄 Обновить

These are the ONLY states where switching is allowed. If trainee sees the list (full or empty) — tabs are blue.

### Blocked (cannot switch tabs)
1. **Call card open** — trainee clicked [1][2][3][4], viewing a contact's card with 📞 call button, disposition buttons, webapp button
2. **Call in progress** — trainee pressed 📞, phone is ringing or talking (card stays visible with call status)
3. **Post-call disposition** — call ended, trainee choosing outcome (Поговорили / Не поговорили / etc.)
4. **Adding contact** — `AddContactSG.waiting_phone`, trainee typing phone number after pressing «➕ Добавить анкету»

States 1-3 are all "on the card" — the trainee opened a contact and is interacting with it. State 4 is a separate flow but also not on the list.

**Note:** Webapp (Mini App) is NOT in the blocked list — Telegram does not send events when webapp opens/closes, so the bot cannot detect this state.

## Implementation approach

Mirror the 💎 Потенциальные pattern:

### 1. Visual block — `set_anchor_block` calls in call_bot handlers

**When card opens** (trainee clicks [1][2][3][4]):
```python
await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset({"potential", "qa"}))
```

**When returning to list** (back button, disposition complete, /start):
```python
await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

### 2. Hard block — coordinator check

Add to `tab_render_coordinator.py` alongside the existing potential check:
```python
if current == "obzvon" and target in ("potential", "qa"):
    # Check if trainee is on a card or in a flow
    # (implementation depends on how call_bot tracks "card is open")
    ...
```

### 3. Determine "is on card" for call_bot

Need to investigate: how does call_bot track whether a card is open? Options:
- FSM state (like `CardSG.viewing` in potential)
- Redis session field (like `opened_contact_id` in potential)
- `AddContactSG.waiting_phone` state

The design session for this phase should investigate the call_bot card mechanism and decide the detection approach.

## Files to investigate (during plan phase)

| Area | Files |
|---|---|
| Call card open/close | `call_bot/features/trainee/handlers/batch.py`, `card.py` |
| Tab coordinator | `call_bot/services/tab_render_coordinator.py` |
| Anchor block mechanism | `call_bot/services/main_message_service.py` |
| Add contact flow | `call_bot/features/trainee/handlers/add_contact.py` |
| Disposition handlers | `call_bot/features/trainee/handlers/disposition.py` |
| Call handlers | `call_bot/features/trainee/handlers/call.py` |
| Reference (potential) | `potential/features/potential_pipeline/handlers/list.py`, `card.py` |

## Scope

This phase needs a full design session — the implementation depends on how call_bot tracks card state, which needs code investigation. The approach above is directional; exact file changes will be determined in the design.

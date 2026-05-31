# Phase S60 — Block tab switching from 📞 Обзвон when not on list

## Problem

In 💎 Потенциальные, tab switching is blocked when the trainee is on a card or
in a flow — the tab buttons turn red and a popup says «Сначала вернитесь на
список». In 📞 Обзвон there is NO such blocking: the trainee can switch tabs from
any state (card, call in progress, disposition, add-contact). This is
inconsistent and can corrupt the trainee's in-progress state (e.g. abandoning a
half-finished add-contact flow with dangling FSM state).

S60 makes 📞 Обзвон behave exactly like 💎 Потенциальные.

## Required behaviour

### Tabs BLUE (switching allowed)
The trainee can switch to another tab ONLY when looking at the list:
- batch list with contacts (the [1][2][3][4] buttons)
- empty batch (placeholder + 🔄 Обновить)

### Tabs RED (switching blocked)
When the trainee taps a red tab → no switch, toast popup appears:
- RU: «Сначала вернитесь на список»
- UZ: «Avval ro'yxatga qayting»

Blocked states:
1. **Call card open** — trainee opened a contact (📞 call, disposition, webapp buttons visible)
2. **Call in progress** — phone ringing / talking (card stays visible)
3. **Post-call disposition** — choosing the outcome (Поговорили / Не поговорили / …)
4. **Add-contact flow** — ALL of it:
   - entering the phone number (`AddContactSG.waiting_phone`)
   - the «номер свободен» screen (with «Создать»)
   - the «номер занят» screen
   Decision (confirmed): tabs stay RED across the whole add-contact flow. They
   turn blue only when the trainee presses «Отмена» and returns to the list —
   matching the rule "blue only when purely on the list".

### Not blocked
- **Webapp (Mini App)** — Telegram sends no event when the webapp opens/closes,
  so the bot cannot detect this state. Known limitation, left as-is.

### Transitions
- **Turn RED:** when a card opens; when the add-contact flow is entered.
- **Turn BLUE:** on «Назад» to the list; on «Отмена» in add-contact; on `/start`.

## Reuse — nothing new invented
- Popup text — `tab_blocked_from_card_popup()` already exists in
  `libs/templates/main_keyboard.py` (same text used by Потенциальные).
- Red/blue colouring — `build_tab_row(blocked_tabs=...)` already supports it.
- `MainMessageService.set_anchor_block(blocked_tabs=...)` already exists in
  call_bot — it is currently never called. S60 starts calling it.

## How the bot knows the trainee is "off the list"

Two signals, both in the trainee Redis session (`RedisTraineeSession`), so the
state survives a bot restart and the coordinator needs no Telegram/FSM types:

1. **`current_contact_id`** — already exists. Set when a card opens
   (`card.py` `handle_on_contact`), cleared on «Назад» (`batch.py` `on_back`),
   on card-vanished (coordinator), and on `/start`. Call-in-progress and
   disposition keep the card open, so this one signal already covers blocked
   states 1–3.

2. **`adding_contact`** (NEW boolean field) — covers blocked state 4. Set `True`
   when the add-contact flow is entered (`add_contact.py` `on_add_contact`),
   cleared (`False`) on «Отмена» (`on_cancel_add`) and on `/start`.

**Why a dedicated flag, not the FSM state:** `on_phone_input` clears the FSM
state BEFORE rendering the «свободен»/«занят» screens. If detection read the FSM
state, the block would leak on those two screens (FSM empty, but trainee not on
the list). A persisted flag keeps the red buttons and the hard block consistent
across the entire add-contact flow.

## Two-level defence (mirror of Потенциальные)

1. **Visual block** — `set_anchor_block` paints the tab buttons red on card open
   and on add-contact entry; resets to blue on back-to-list, cancel, `/start`.
2. **Hard block** — the tab-switch coordinator refuses the switch (returns the
   popup) when, leaving 📞 Обзвон, the trainee has a card open
   (`current_contact_id`) OR is in the add-contact flow (`adding_contact`).
   This catches the case where the red buttons are stale (race / restart).

The hard block is added symmetrically to the existing Потенциальные → Обзвон
check already in the coordinator.

## Files affected

| Area | File | Change |
|---|---|---|
| Session storage | `call_bot/repositories/redis_session.py` | add `adding_contact` get/set |
| Hard block | `call_bot/services/tab_render_coordinator.py` | add `obzvon → potential/qa` block branch |
| Visual block — card open | `call_bot/features/trainee/handlers/card.py` | `set_anchor_block` on card open |
| Visual block — back | `call_bot/features/trainee/handlers/batch.py` | reset block on `on_back` |
| Visual block — add entry/exit | `call_bot/features/trainee/handlers/add_contact.py` | set/reset block + `adding_contact` flag |
| Reset on /start | `call_bot/features/trainee/handlers/start.py` | clear `adding_contact` (fresh anchor is already blue) |
| Reference (do not change) | `potential/.../handlers/list.py`, `card.py` | pattern source |

## Spec sync
Final plan task updates `docs/call/` so the business spec describes the new
tab-blocking behaviour in 📞 Обзвон (every blocked screen, the popup text,
RU/UZ) for a non-technical reader.

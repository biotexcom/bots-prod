# System — tabs (anchor tab row + lock + popups)

Technical twin of `docs/call/tabs.md`. Source of truth: `call_bot/` code.

## Tab row — `libs/templates/main_keyboard.py`

`build_tab_row(active_tab, blocked_tabs)` builds `[📞][💎][❓]` via `styled_button`:
- `tab in blocked_tabs` → `style="danger"` (red), overrides everything.
- `active_tab == tab` → `style="success"` (green).
- else → `style="primary"` (blue).

`TabSwitch(CallbackData, prefix="tab")` carries the target. `LOCKED_TABS = frozenset({"potential", "qa"})` — only 💎/❓ can be blocked (📞 never). The red block is on while a card is open or the add-contact flow is active (the anchor predicate lives in `MainMessageService.sync_obzvon_anchor` — see `system/calling.md`, `system/add-contact.md`).

## Popups

- already-active: `tab_already_active_popup()` = `Эта вкладка уже активна` / `Bu tab allaqachon faol`.
- blocked: `Сначала вернитесь на список` / `Avval ro'yxatga qayting`.
- helper unavailable: `tab_render_coordinator.py` (lines ~161, ~168) → `popup_text="⚠️ Q&A недоступен"` — **RU-only, a known i18n bug**. The string is hardcoded Russian with no Uzbek branch. Fix it in a later phase; do NOT fix here (this phase is docs-only).

## Double guard

1. Visible colour (restored on every redraw).
2. `TabRenderCoordinator.switch_tab` re-checks the lock server-side and rejects the switch even if the colour slipped.

## Files

`libs/templates/main_keyboard.py` (`build_tab_row`, `TabSwitch`, `LOCKED_TABS`, `tab_already_active_popup`, `styled_button`), `call_bot/services/tab_render_coordinator.py` (`switch_tab`, the RU-only popup), `call_bot/services/main_message_service.py` (the red-block predicate), the tab-switch handler in `features/trainee/handlers/`.

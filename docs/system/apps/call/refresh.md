# System — refresh (🔄 history-API fallback)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-refresh/SKILL.md`. Source of truth: `call_bot/` code.

The 🔄 button is a webhook fallback: if `CALL_END` never arrives, the trainee taps 🔄 to query the Unitalk History API and resolve the call by hand. Visible only in CALLING (`is_calling=True` in `build_card_keyboard`).

## Six flows — `CallService.refresh` + `on_refresh`

- **Е (result already stored, card stuck):** `state.result is not None` (webhook stored it but the Telegram re-render failed) → re-render the card immediately, NO history call (`logger.info("refresh_rerender_stored_result")`).
- **Г (too early):** `now - state.started_at < 5` → `RefreshResult(too_early=True)` → toast `refresh_too_early`. **Threshold is 5 seconds** (`call_service.py:150`). The deleted `trainee/call-refresh.md` said "15 сек" throughout — that is OUTDATED; the code value is 5.
- **А (final record found):** query `api/history/get` with `[started_kyiv - 5min, now_kyiv + 5min]` (`timedelta(minutes=5)`; the old doc's "±1 hour" is outdated — code uses ±5 min), filter `phone.lstrip("+") in entry.to`, final record = `entry.state is not None and entry.seconds_full_time > 0` → `set_result` + `mark_called` → render DONE.
- **В (still ringing):** records exist but none final → toast `refresh_still_calling`.
- **Б (call lost):** no records for the phone → `clear_calling` → render INITIAL; contact NOT counted, can be re-called.
- **Д (API down):** timeout / 500 → toast `refresh_api_error`.

Stale 🔄 outside CALLING → silently ignored. Unknown state in history → treated as final (card shows the ⚠️ unknown result).

## Counting

Contact is processed once `result` is in Redis (flows А and Е). The webhook path records the same way — no difference. All `callback.answer` here are toasts (`show_alert=False`).

## Files

`features/trainee/handlers/card.py` (`on_refresh`), `services/call_service.py` (`refresh`), `features/trainee/render_card.py` (`build_card_keyboard`), `features/trainee/templates/contact_card.py` (`btn_refresh`, `refresh_too_early`, `refresh_still_calling`, `refresh_api_error`), `services/protocols.py` (`CallHistoryReader`), `providers/unitalk.py`. Cross-link `system/calling.md`, `system/telephony.md`, `call_bot/.claude/rules/unitalk-api.md` (history API details).

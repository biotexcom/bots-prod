---
paths:
  - "apps/call_bot/**"
---

# Handlers — обзвон (call_bot) feature specifics
Auto-loads only when the session touches `apps/call_bot/**`. Section numbers continue `handlers.md` (§27–29 moved here 2026-07-12, retro-P11).
## Trainee /start
27. **/start drains old + installs main message.** Flow: drain legacy keyboard anchor → batch-delete tracked `cleanup_msg_ids` in chunks of 100 (Bot API limit), suppressing `TelegramBadRequest` / `TelegramNotFound`; `TelegramForbiddenError` propagates → reconcile batch → reset session (preserves cursor + call states) → load_batch → install anchor + main, save both ids in Redis AND track in `cleanup_msg_ids` for next /start.
28. **Tab-switch callback handler.** Single `@router.callback_query(TabSwitch.filter())` delegates to `TabRenderCoordinator.switch_tab(tid, target=callback_data.to)`. On already-active tap, sets `callback_answer.text` for the toast. Module-level handler function extracted for direct test invocation.
29. **Card handlers track `current_contact_id`.** `on_contact` saves it after a successful card fetch; `on_back` clears it (None). Webhook uses this field via `WebhookCardRenderer.render_if_active` to decide whether to render.

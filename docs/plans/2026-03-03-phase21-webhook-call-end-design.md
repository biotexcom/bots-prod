# Phase 21: Webhook — CALL_END from Unitalk (Design)
## Problem
After a manager presses "Call", Unitalk initiates the call and eventually sends a `CALL_END` webhook with the result (`ANSWER`, `NOANSWER`, `BUSY`, etc). Currently there is no webhook receiver — the bot has no way to learn that the call ended or what the result was. The manager must manually press Reached/Not Reached buttons.
## Goals
1. Receive `CALL_END` webhooks from Unitalk via an aiohttp HTTP server running alongside polling
2. Update the manager's FSM batch `call_state` automatically from webhook data
3. Instantly redraw the manager's open dialog (contact card or batch list) via aiogram-dialog `BgManagerFactory`
4. Keep manual Reached/Not Reached buttons as fallback if webhook doesn't arrive
## Architecture
```
Manager presses "Call"
  → UnitalkService.direct_call(sip, number, meta="{contact_id}:{telegram_id}")
  → Unitalk calls SIP line → conversation → hang up
  → Unitalk POST /webhook/unitalk with CALL_END

aiohttp server (port from settings.webhook_port, default 8080):
  POST /webhook/unitalk
    1. Verify X-Webhook-Secret header
    2. Parse JSON → CallEndPayload (Pydantic)
    3. Parse meta → contact_id, telegram_id
    4. Map call.state → "reached" / "not_reached"
    5. HSET webhook:call_results:{telegram_id} {contact_id} → JSON({call_state, seconds_talk})
    6. BgManagerFactory.bg(bot, telegram_id, telegram_id).update({}) → trigger dialog redraw
    7. Return 200

Dialog getters (batch_list_getter, contact_card_getter):
    1. Check Redis HGETALL webhook:call_results:{telegram_id}
    2. If results exist → merge into dialog_data["batch"] call_state → HDEL consumed entries
    3. Render with updated status icons / result text
```
## Key Decisions
### 1. Composite meta format
`meta=f"{contact_id}:{telegram_id}"` — webhook instantly identifies both the contact and the manager. No DB lookup needed. Meta is well under Unitalk's 1000 char limit.
### 2. Separate Redis namespace for webhook results
Webhook writes to `webhook:call_results:{telegram_id}` (Redis hash). Dialog getters merge results into the FSM batch and delete consumed entries. This avoids reaching into aiogram-dialog's internal FSM data structure.
- Key: `webhook:call_results:{telegram_id}`
- Type: Hash
- Field: `{contact_id}`
- Value: `{"call_state": "reached", "seconds_talk": 9}`
- TTL: 3600 seconds (safety net for orphaned entries)
### 3. BgManagerFactory for instant dialog redraw
`setup_dialogs(dp)` returns `BgManagerFactory`. The webhook handler uses `bg_factory.bg(bot, user_id=telegram_id, chat_id=telegram_id)` to create a background manager, then calls `.update({})` to trigger a redraw of the manager's current dialog window. The getter re-reads FSM (now with merged webhook results) and the card/list updates instantly.
### 4. Manual buttons as fallback
Reached/Not Reached buttons remain visible when `call_state is None`. Once webhook sets `call_state`, the buttons disappear and a result text is shown instead. If webhook never arrives, manager can still manually set the result.
### 5. Call state mapping
| Unitalk `call.state` | Mapped `call_state` | Icon |
|---|---|---|
| `ANSWER` | `reached` | ✅ |
| `NOANSWER` | `not_reached` | ❌ |
| `BUSY` | `not_reached` | ❌ |
| `FAIL` | `not_reached` | ❌ |
| `CHANUNAVAIL` | `not_reached` | ❌ |
| `UNREACHABLE` | `not_reached` | ❌ |
| `NOT_EXIST` | `not_reached` | ❌ |
## File Structure
### New files
```
call_bot/
  webhook/
    __init__.py                    # empty
    server.py                      # create_webhook_app() + run_webhook_server()
    unitalk.py                     # handle_call_end() — webhook handler
    models.py                      # CallEndPayload, CallData (Pydantic models)
  services/
    webhook_result_store.py        # WebhookResultStore — Redis hash read/write/delete
  providers/
    webhook.py                     # WebhookProvider (APP scope: WebhookResultStore)
```
### Modified files
```
main.py                            # capture bg_factory, create webhook app, TaskGroup for polling + webhook
call_bot/config.py                 # + webhook_port: int = 8080
call_bot/features/manager/dialog/
  windows/contact_card.py          # getter merges webhook results, conditional button visibility
  windows/batch_list.py            # getter merges webhook results into batch
  __init__.py                      # update Window widgets for conditional result display
call_bot/features/manager/
  templates.py                     # new templates: call_result_reached(seconds), call_result_not_reached
call_bot/services/unitalk_service.py  # meta format change (already sends contact_id, add telegram_id)
```
## main.py Changes
```python
# Phase 20 (current):
setup_dialogs(dp)                  # return value ignored
await dp.start_polling(bot)

# Phase 21 (new):
bg_factory = setup_dialogs(dp)     # capture BgManagerFactory
webhook_app = create_webhook_app(
    settings=settings, bot=bot, bg_factory=bg_factory, redis=redis_client,
)
async with asyncio.TaskGroup() as tg:
    tg.create_task(dp.start_polling(bot))
    tg.create_task(run_webhook_server(webhook_app, port=settings.webhook_port))
```
## Contact Card UI States
**Before call (call_state is None)**:
```
👤 Мохинур
📞 +998901234567
🏙 Ташкент ...
[📞 Позвонить]
[✅ Дозвонилась]  [❌ Не дозвонилась]
[◀️ Назад]
```
**After webhook (call_state = "reached")**:
```
👤 Мохинур
📞 +998901234567
🏙 Ташкент ...
✅ Дозвонилась (9 сек)
[◀️ Назад]
```
**After webhook (call_state = "not_reached")**:
```
👤 Мохинур
📞 +998901234567
🏙 Ташкент ...
❌ Не дозвонилась
[◀️ Назад]
```
## Security
- `X-Webhook-Secret` header verified before processing any payload
- Invalid/missing secret → 403 Forbidden
- Unknown event types → 200 OK (ignore silently)
- Malformed JSON → 400 Bad Request
- No PII in logs (only contact_id, telegram_id, call state)
## Error Handling
- Webhook returns 200 even if BgManager update fails (Unitalk should not retry due to our internal errors)
- BgManager errors (manager has no active dialog) are logged and swallowed — webhook result is still stored in Redis
- Redis write errors → log and return 500 (Unitalk will retry)
## Testing Strategy
- Unit tests for webhook handler: mock Redis + BgManagerFactory, verify secret check, meta parsing, state mapping
- Unit tests for WebhookResultStore: read/write/delete with fakeredis
- Integration tests for getter merge: verify batch_list_getter and contact_card_getter correctly merge webhook results
- E2E test: direct_call → mock webhook → verify card updates

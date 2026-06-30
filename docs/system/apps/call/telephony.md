# System — telephony (Unitalk operator line, directCall, SIP errors)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-telephony/SKILL.md`. Source of truth: `call_bot/` code.

## Operator identity

Each trainee = a Unitalk **operator** with three fields on the `Manager` model (`libs/models/manager.py`):
- `sip_line: str | None` — her SIP line id (e.g. `"10884"`).
- `unitalk_login` / `unitalk_password` — her softphone credentials.

The softphone (browser dialer) is external to the bot; the trainee signs in and sets status «В сети» there. The bot only triggers the outbound call from her line.

## Call path

`CallService.call(contact_id, manager, ...)` (`services/call_service.py`):
- reads `sip_line = manager.sip_line`; if `None` → logs `call_error reason=no_sip_line` and surfaces the no-SIP error.
- otherwise calls `self._call_initiator.direct_call(sip=sip_line, number=, meta=)`.

`UnitalkServiceInitiator.direct_call` (`services/unitalk_service.py`) → `POST {api_url}/phones/directCall` with params `{sip, number, meta}` and `Authorization` header. `meta` is an opaque string echoed back in the webhook/history (not persisted across calls). `>=500` → `raise_for_status` (retryable); `>=400` or body `status=="Error"` → `_handle_api_error`; non-JSON body → `UnitalkError`; unknown body status → logged at ERROR, treated as success (fail-safe).

## Error hierarchy → card templates

Domain errors (`call_bot/errors.py`): `UnitalkError(InfraError)` → `SipNotFoundError(sip=)`, `SipNotReadyError(sip=)` (offline/busy); `WrongPhoneError(UserError)`.

Card error map (`templates/contact_card.py::_CALL_ERROR_MAP`, keyed by the `CallError` value the handler stores):

| key | template | message RU |
|---|---|---|
| `sip_not_found` | `call_error_no_sip` | `🛑 Ваш SIP номер не работает` |
| `sip_busy` | `call_error_sip_busy` | `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»` |
| `wrong_phone` | `call_error_wrong_phone` | `⚠️ Номер неверный, обзванивайте следующих` |
| `api_down` | `call_error_generic` | `⚠️ Проблемы с телефонией, попробуйте через полчаса` |

All before-call errors keep 📞 EXCEPT `wrong_phone` (which trashes the contact — see `system/calling.md`).

## Unitalk API surface

`POST phones/directCall` — params `sip`, `number`, `meta`. `POST api/history/get` — used by the refresh button as a webhook fallback (see `system/refresh.md`). Webhook events `CALL_END` / `CALL_ANSWER` (`api/routes/unitalk.py`). Full API notes live in `call_bot/.claude/rules/unitalk-api.md`.

## Files

- `services/call_service.py` (`call`)
- `services/unitalk_service.py` (`direct_call`, `_handle_api_error`)
- `services/protocols.py` (`CallInitiator`, `CallHistoryReader`)
- `providers/unitalk.py`
- `errors.py` (`UnitalkError`, `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`)
- `features/trainee/templates/contact_card.py` (error templates)
- `libs/models/manager.py` (`sip_line`, `unitalk_login`, `unitalk_password`)

## Cross-links

- Result codes (Q.850) and the final-status rule → `system/sip-cause-codes.md`.
- The 🔄 history-API recovery → `system/refresh.md`.
- Card states / button matrix → `system/calling.md`.

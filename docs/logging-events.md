# Logging events registry (analytics keys)

Event names are analytics keys — renaming breaks dashboards. This file is the
registry required by `.claude/rules/logging.md` §8. The behavioural-capture
events below are CENTRAL: emitted once by `BehaviourLogMiddleware` for EVERY
surface (обзвон / потенциальные / помощник), never by individual handlers.

## Central behavioural capture (`libs/middleware/dispatcher/behaviour_log.py`)
| Event | When | Key fields |
|---|---|---|
| `button_pressed` | any inline button (POST-phase, above throttle) | `callback_data`, `seq` |
| `message_received` | any inbound message | `text`, `content_type`, `seq` |
| `popup_shown` | a `callback.answer` toast with text was shown | `text` |
| `contact_id_resolve_failed` | the open-contact Redis read failed (WARNING) | _(traceback via `exc_info`)_ |

## Standard context keys (bound in contextvars, on every event of an update)
| Key | Bound by | Meaning |
|---|---|---|
| `user_id` | `LoggingContextMiddleware` | Telegram id of the actor |
| `update_type` | `LoggingContextMiddleware` | aiogram update type |
| `flow_run_id` | `LoggingContextMiddleware` | per-update uuid4 correlating one submission's fan-out |
| `manager_id` | `ManagerAccessMiddleware` / webhook | manager's Telegram id |
| `manager` | `ManagerAccessMiddleware` | manager pseudonym |
| `contact_id` | `BehaviourLogMiddleware` (open card) / webhook | the girl the update is about |

## Surface determination for `contact_id`
`BehaviourLogMiddleware` reads the trainee's `active_tab` (single source of
truth): `obzvon` → `current_contact_id`, `potential` → `opened_contact_id`,
otherwise none. The Unitalk webhook handlers bind `contact_id` from the call meta.

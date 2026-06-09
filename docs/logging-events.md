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

## Phones & dialability (Phase B)
Business events emitted by handlers/services (behavioural button/message capture
is inherited from `BehaviourLogMiddleware`, never re-logged here). `entered`
carries the full typed phone — PII is allowed in log FIELDS per `logging.md` §2.
| Event | When | Key fields |
|---|---|---|
| `phone_rejected_invalid` | add-contact: typed number is unparseable | `telegram_id`, `entered` |
| `phone_rejected_unsupported_country` | add-contact: valid number outside the 7 supported countries | `telegram_id`, `entered` |
| `phones_normalized` | form create/update: `normalize_phones` ran | `count`, `has_uz_phone`, `star_moved_to_uz` |

## Потенциальные list resilience (5-bugfixes Bug 4)
| Event | When | Key fields |
|---|---|---|
| `candidate_fold_failed` | a contact's stored stage-date payload is corrupt (`ValueError`/`KeyError`); the row is skipped in the list AND the filter counts, logged at ERROR → forwarded to the error topic | `contact_id` |

## Scheduler (`libs/scheduler/scheduler.py`)
The APScheduler engine surfaces a crashing timed job via an `EVENT_JOB_ERROR`
listener (APScheduler swallows job exceptions by default). This replaces the old
hand-rolled-loop `obzvon_lock_sweep_loop_error`.
| Event | When | Key fields |
|---|---|---|
| `scheduled_job_failed` | a scheduled job raised (e.g. the nightly obzvon-lock sweep); logged at ERROR → error topic | `job_id`, _(traceback via `exc_info`)_ |

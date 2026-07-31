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
| `phone_rejected_unsupported_country` | add-contact: valid number outside the 8 supported countries | `telegram_id`, `entered` |
| `phones_normalized` | form create/update: `normalize_phones` ran | `count`, `has_uz_phone`, `star_moved_to_uz` |

## Потенциальные list resilience (5-bugfixes Bug 4)
| Event | When | Key fields |
|---|---|---|
| `candidate_fold_failed` | a contact's stored stage-date payload is corrupt (`ValueError`/`KeyError`); the row is skipped in the list AND the filter counts, logged at ERROR → forwarded to the error topic | `contact_id` |

## Claude engine — Agent SDK session memory (claude-sdk-memory phase)
Engine/session events shared by all three Claude surfaces (QA assistant + both
normalizer tiers). The full per-event table (fields, levels, semantics) lives in
`docs/system/apps/potential/logging-events.md` § Normalizer; key additions:
| Event | Level | Meaning |
|---|---|---|
| `claude_session_resume_failed` | WARNING | resume fallback — ONE silent fresh retry; the ONE non-error Claude event |
| `claude_session_cleared` | INFO | a memory-deletion boundary ran (confirm / cancel / entry / tab-leave) |
| `claude_transcript_appended` / `claude_transcript_loaded` | DEBUG / INFO | SDK Redis mirror write / resume hydration read |
| `claude_mirror_append_failed` | WARNING | the SDK dropped a mirror batch after 3 retries — a memory hole, the turn unaffected |
| `normalizer_confirm_failed` / `qa_task_failed` / `normalizer_task_failed` | ERROR | last-resort no-dead-end guards: log once, restore state, banner (qa: only if nothing was delivered yet) |
| `normalizer_cancel_kill_failed` / `normalizer_confirm_memory_clear_failed` | ERROR | memory housekeeping failed — the user action (Cancel / confirmed save) still completes; leftovers expire by TTL |
| `normalizer_stale_flow_button` | INFO | a stale `[✏️/◀/✅]` click on an expired note — keyboard stripped, session-expired notice sent (no save, no loss) |
| `claude_unknown_message` | DEBUG | unknown SDK message subtype dropped from the event surface, traced |
Routing change (design §2.5): every `classify_error` consumer (`qa_claude_error`,
`normalizer_claude_error`, `normalizer_translation_error`) now logs at ERROR —
the transient/serious severity split is removed; ALL Claude errors reach the topic.

## Потенциальные report — qa handler surface (MCP1)
The report SERVICE events (`report_built` / `report_empty`) live in
`docs/system/apps/potential/logging-events.md`. The qa report-button handler emits:
| Event | Level | Emitted by | Meaning |
|---|---|---|---|
| `report_requested` | INFO | `qa.features.qa_assistant.handlers.report_handler` | the manager picked a window (`tid`, `kind`) — flow start |
| `report_failed` | ERROR | same | the build raised (DB / openpyxl); a bilingual fallback is sent + forwarded to the error topic (`tid`, `kind`, traceback via `exc_info`) |
| `owner_started` | INFO | `call_bot.features.trainee.handlers.start` | an owner `/start` installed the qa-only surface (`telegram_id`, `main_msg_id`) |
| `owner_tab_switch_rejected` | INFO | `call_bot.features.trainee.handlers.tab_switch_callback` | a stale obzvon/potential tab tap by an owner was rejected (`telegram_id`, `target`) |

## Scheduler (`libs/scheduler/scheduler.py`)
The APScheduler engine surfaces a crashing timed job via an `EVENT_JOB_ERROR`
listener (APScheduler swallows job exceptions by default). This replaces the old
hand-rolled-loop `obzvon_lock_sweep_loop_error`.
| Event | When | Key fields |
|---|---|---|
| `scheduled_job_failed` | a scheduled job raised (e.g. the nightly obzvon-lock sweep); logged at ERROR → error topic | `job_id`, _(traceback via `exc_info`)_ |

## medtrack conduit foundation (MED0 — libs/infra)
New `libs/` events shipped by the medtrack foundation. All are surface-gated +
UNREACHABLE in prod until a later phase wires a caller (LAB1/LAB2) — they fire
only in tests today. Module tag (`_add_module`, `libs/core/logging_config.py`):
`claude_process_started` is emitted from `libs.llm.engine.claude_process_manager`
(contains `claude` → `module=assistant`); the `document_read_*`, `topic_*`, and
`group_*` events are emitted from plain `libs.*` modules → no `module` field (the
consuming feature's own business events carry the project tag once LAB1/LAB2
ship). Confirmed, not a gap.
| Event | Level | Emitted by | Meaning |
|---|---|---|---|
| `claude_process_started` | INFO | `libs.llm.engine.claude_process_manager` | gained a `pool=<name>` field (the per-pool concurrency discriminator) |
| `document_read_started` | INFO | `libs.llm.engine.document_reader` | a one-shot document read began (`tid`, `surface`, `file_id`, `route`, `rule`); fix-2b §4.2 moved it AFTER file resolution so it carries the chosen eye (`route` = `gemini`/`claude`) and the precedence rule that picked it; raw bytes NEVER logged |
| `document_read_completed` | INFO | same | read finished (`tid`, `doc_type`, `parse_ok`, `field_count`) |
| `document_read_parse_failed` | WARNING | same | the reply was empty/malformed (or a stream error) → `unreadable` facts returned |
| `vision_fallback` | WARNING | same | the chosen primary returned `unreadable` → the other eye retries (`tid`, `surface`, `route` = the primary that failed) |
| `mcp_tool_denied` | WARNING | `libs.llm.mcp.server` | the two-axis double-lock refused a tool (`tool`, `role`, `surface`) — replaces `mcp_tool_role_denied` |
| `topic_created` | INFO | `libs.topics.topic_service` | a board/personal forum topic was created (`group_id`, `thread_id`, `key`/`kind`) |
| `topic_deleted` | INFO | same | a topic was deleted or was already gone (`group_id`, `thread_id`, `already_gone`) |
| `topic_delete_failed` | ERROR | same | a REAL delete failure (kicked / lost rights) → mark kept, retried next sweep |
| `topic_restored` | INFO | same | a topic was rebuilt from `file_id`s (`group_id`, `thread_id`, `files`) |
| `topic_restore_file_unavailable` | WARNING | same | a stale `file_id` could not be re-posted → placeholder posted, rebuild continued |
| `topic_create_race_lost` | WARNING | same | the create-lock was lost and the thread cache was still empty |
| `topic_sweep_run` | INFO | same | the DB-fallback sweep ran (`deleted`, `now`) |
| `group_access_denied` | INFO | `libs.middleware.feature.topic_group_guard` | a non-allowed button in a group surface → toast + stop (`chat_id`, `user_id`) |
| `group_text_deleted` | INFO | same | a junk/non-allowed text in a group surface was deleted (`chat_id`, `user_id`, `allowed`) |

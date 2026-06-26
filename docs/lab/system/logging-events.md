# Lab — Logging Event Registry

> `module=lab`. Analytics keys — renaming any `event` breaks dashboards; add, never rename.
> Behavioural capture (`button_pressed` / `message_received` / `popup_shown`) is inherited
> from the central `BehaviourLogMiddleware` and is NOT re-emitted by lab handlers.

## Send lifecycle (`lab/services/send_service.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_send_created_started` | INFO | `lab_id`, `program`, `flow_run_id` |
| `lab_send_created_completed` | INFO | `send_id`, `flow_run_id` |
| `lab_came_started` | INFO | `send_id` |
| `lab_came_completed` | INFO | `send_id` |
| `lab_no_show_started` | INFO | `send_id` |
| `lab_no_show_completed` | INFO | `send_id` |

## Repository (`lab/repositories/lab_repo.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_send_row_created` | INFO | `send_id`, `lab_id` |

## Board handlers (`lab/features/board/handlers.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_board_edit_failed` | WARNING | `error` — a board-card edit hit a stale/forbidden message; the action's DB write already landed, only the render was lost |

## Topic sweep (`scheduled_jobs.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_topic_sweep_started` | INFO | — |
| `lab_topic_sweep_completed` | INFO | `deleted` |
| `lab_topic_sweep_startup_failed` | ERROR | (in `main.py`) the one-shot startup catch-up pass failed — logged, startup continues |

## Inherited — topic engine (`libs/services/topic_service.py`, `module=lab` in this surface)

| Event | Level | Keys |
|---|---|---|
| `topic_created` | INFO | `group_id`, `key`, `thread_id` |
| `topic_deleted` | INFO | `group_id`, `thread_id`, `already_gone` |
| `topic_restored` | INFO | `group_id`, `thread_id`, `files` |
| `topic_sweep_run` | INFO | `deleted`, `now` |
| `topic_create_race_lost` | WARNING | `group_id`, `key` — a concurrent `📂` create won the lock; this caller created after the poll window |
| `topic_restore_file_unavailable` | WARNING | `group_id`, `thread_id`, `file_kind`, `error` — a stale `file_id` on rebuild → placeholder posted |
| `topic_delete_failed` | ERROR | `group_id`, `thread_id`, `error` — kicked / lost rights; mark kept, retried next sweep |

## Inherited — group guard (`libs/middleware/feature/topic_group_guard.py`)

| Event | Level | Keys |
|---|---|---|
| `group_access_denied` | INFO | `chat_id`, `user_id`, `surface` — a non-operator pressed a board button |
| `group_text_deleted` | INFO | `chat_id`, `user_id`, `allowed` — text in the board topic (bot-cards-only) or non-operator text deleted |
| `group_delete_skipped` | INFO | `chat_id`, `error` — the junk message was already gone / too old |

# apps/doctor — logging events (ф4 conveyor-2-core)

The `module` tag for every doctor logger is `doctor`
(`libs/core/logging_config.py::_module_for`). All behavioural events are INFO
(visible on prod); errors that must reach the Telegram error topic are ERROR.

## Board / topic / delivery (doctor side)

| event | level | where | keys |
|---|---|---|---|
| `doctor_topic_opened_started` / `doctor_topic_opened_completed` | INFO | `DoctorBoardService.open_case_surface` / `ensure_topic` | `case_id`, `action` (`touch`/`rebuild`) |
| `doctor_topic_card_pinned` | INFO | `_post_anchor` | `case_id`, `message_id` |
| `doctor_board_card_posted` | INFO | `_post_board_card` | `case_id`, `message_id` |
| `doctor_board_keyboard_repainted` | INFO | `refresh_board_keyboard` | `case_id` |
| `doctor_topic_thread_gone` | WARNING | `post_to_topic` (F-Z4a self-heal) | `case_id`, `thread_id` |
| `doctor_delivery_video_fallback` | WARNING | `DoctorDeliveryService._resolve_video` (D6) | `file_id`, `reason` |
| `doctor_board_bootstrapped` | INFO | `features/board/_bootstrap_boards` | `group_id` |
| `doctor_board_bootstrap_failed` | ERROR | bootstrap (isolated per group) | `group_id` |
| `doctor_board_edit_failed` | WARNING | `card_ops` (stale-card edit suppressed) | `message_id` |
| `doctor_topic_sweep_started` / `doctor_topic_sweep_completed` | INFO | `scheduled_jobs._run_doctor_topic_sweep_once` | `deleted` |

Every dispatch binds `flow_run_id` + carries `contact_id` + `send_id`
(+ `case_id` / `round_no` once known). The potential-side dispatch/sweep events
(`doctor_dispatch_*`, `doctor_sweep_*`) are catalogued in
`system/apps/potential/logging-events.md`.

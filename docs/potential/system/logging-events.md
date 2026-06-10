# Potential — Logging Event Registry

> Analytics keys. Renaming any `event` breaks dashboards — add, never rename.

## Pipeline entry (call_bot → Потенциальные)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `pipeline_entry_started` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `telegram_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_added` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `event_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_failed` | ERROR | `call_bot.features.trainee.handlers.disposition` | `contact_id`, `telegram_id`, `disposition` |

## Normalizer (assistant text-input flow)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `claude_process_started` | INFO | `libs.services.claude_process_manager` | `tid`, `pid`, `model` (`sonnet` \| `opus`) — a fresh process per question |
| `claude_process_message_sent` | INFO | `libs.services.claude_process_manager` | `tid`, `question` |
| `claude_process_stream_end` | INFO | `libs.services.claude_process_manager` | `tid`, `answer_len` |
| `claude_process_stream_timeout` | WARNING | `libs.services.claude_process_manager` | `tid`, `idle_s` (per-read idle window elapsed → process killed) |
| `claude_process_finished` | INFO | `libs.services.claude_process_manager` | `tid` (process-per-question exit — reaped in `send()`'s finally) |
| `claude_surface_left` | INFO | `libs.services.claude_runner` | `tid` (catch-all cleanup ran: QA entry/leave, normalizer entry) |
| `claude_placeholder_send_failed` | ERROR | `libs.services.claude_runner` | `tid`, `error` (bot blocked before the placeholder could be sent — never silently die) |
| `claude_stream_error` | ERROR | `libs.services.claude_runner` | `task_name` (a fire-and-forget runner task crashed) |
| `normalizer_process_killed` | INFO | `libs.services.claude_process_manager` | `tid`, `model` (`sonnet` \| `opus`), `reason` (`cancel` — the only deliberate kill left; process-per-question reaps the rest) |
| `normalizer_cancel_kill` | INFO | `potential.middleware.normalizer_kill` | `tid` (a `fls:cancel` reaps any in-flight process) |
| `normalizer_claude_response` | INFO | `potential.flows.text_input_cli` | `tid`, `contact_id`, `response_text`, `is_clarification` |
| `normalizer_claude_error` | ERROR / WARNING | `potential.flows.text_input_cli` | `tid`, `error`, `category` (#1–#6), `severity` (`transient` \| `serious`) — severity-routed: serious → ERROR (→ topic), transient → WARNING (no topic) |
| `normalizer_translation_error` | ERROR / WARNING | `potential.flows.text_input_cli` | `tid`, `contact_id`, `error`, `category` (#1–#6), `severity` (`transient` \| `serious`) — same severity routing |

## Помощник (❓ QA assistant)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `qa_answer_sent` | INFO | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `answer` |
| `qa_claude_error` | ERROR / WARNING | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `error`, `category`, `severity` — severity-routed (serious → error topic, transient → WARNING) |
| `qa_empty_answer` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question` (empty model output — banner shown, lock freed) |
| `qa_all_processes_stopped` | INFO | `qa.features.qa_assistant.handlers.handler` | — (router shutdown) |

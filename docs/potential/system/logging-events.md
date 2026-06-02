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
| `claude_process_started` | INFO | `libs.services.claude_process_manager` | `tid`, `pid`, `model` (`sonnet` \| `opus`) |
| `normalizer_process_killed` | INFO | `libs.services.claude_process_manager` | `tid`, `model` (`sonnet` \| `opus`), `reason` (`fresh_start` \| `confirm` \| `cancel` \| `error`) |
| `normalizer_cancel_kill` | INFO | `libs.middleware.dialog.normalizer_kill` | `tid` (a `fls:cancel` killed the warm process) |
| `normalizer_claude_response` | INFO | `libs.flows.text_input_cli` | `tid`, `contact_id`, `response_text`, `is_clarification` |
| `normalizer_claude_error` | ERROR / WARNING | `libs.flows.text_input_cli` | `tid`, `error`, `category` (#1–#6), `severity` (`transient` \| `serious`) — severity-routed: serious → ERROR (→ topic), transient → WARNING (no topic) |
| `normalizer_translation_error` | ERROR / WARNING | `libs.flows.text_input_cli` | `tid`, `contact_id`, `error`, `category` (#1–#6), `severity` (`transient` \| `serious`) — same severity routing |

## Помощник (❓ QA assistant)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `qa_answer_sent` | INFO | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `answer` |
| `qa_claude_error` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `error` (Claude failure — surfaces in the error topic) |
| `qa_all_processes_stopped` | INFO | `qa.features.qa_assistant.handlers.handler` | — (router shutdown) |

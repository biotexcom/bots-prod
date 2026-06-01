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
| `normalizer_claude_response` | INFO | `libs.flows.text_input_cli` | `tid`, `contact_id`, `response_text`, `is_clarification` |
| `normalizer_claude_error` | ERROR | `libs.flows.text_input_cli` | `tid`, `error` (Claude failure / empty response — surfaces in the error topic) |
| `normalizer_translation_error` | ERROR | `libs.flows.text_input_cli` | `tid`, `contact_id`, `error` (Uzbek-translation Claude failure — surfaces in the error topic) |

## Помощник (❓ QA assistant)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `qa_answer_sent` | INFO | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `answer` |
| `qa_claude_error` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `error` (Claude failure — surfaces in the error topic) |
| `qa_all_processes_stopped` | INFO | `qa.features.qa_assistant.handlers.handler` | — (router shutdown) |

# Potential — Logging Event Registry

> Analytics keys. Renaming any `event` breaks dashboards — add, never rename.

## Pipeline entry (call_bot → Потенциальные)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `pipeline_entry_started` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `telegram_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_added` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `event_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_failed` | ERROR | `call_bot.features.trainee.handlers.disposition` | `contact_id`, `telegram_id`, `disposition` |

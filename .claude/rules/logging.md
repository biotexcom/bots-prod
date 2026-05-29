# Logging (structlog)
Canonical logging rules for the monorepo. `CLAUDE.md` (During development) carries a short mirror.

## CRITICAL
1. **Per-project `module` tag** — every log line carries a `module` field from the logger name: `call_bot`→`obzvon`, `potential`→`potential`, `qa`/`claude`→`assistant`. Always get loggers via `structlog.get_logger(__name__)`. New top-level project = add its mapping in `libs/logging_config.py::_add_module`. (Shipped in S64.)
2. **Logs are full by meaning** — NEVER truncate user-entered text/content (`[:N]`, `…` forbidden for user input). PII (name/phone) IS logged in full on BOTH dev and prod — deliberate exception to the default "no PII in logs". Exception MESSAGES stay PII-free (`error-handling.md` §6) — unchanged; this exception covers log event FIELDS only. Binary blobs (photo/video/audio/large LLM responses) → log as `type+size+id`, never raw bytes. The only allowed trim is inside `TelegramErrorHandler` for the 4000-char Telegram limit (transport, not the log).
3. **Manager attribution** — when the actor is a known manager/trainee, bind `manager_id` (telegram_id) + `manager` (pseudonym) into contextvars so every downstream event is attributable. `LoggingContextMiddleware` already binds `user_id`+`update_type`; extend it with manager identity once resolved.
4. **100% behavioural capture (level INFO)** — every flow logs: flow start, entry into each step, user input (text / shared contact / pressed button / `content_type`), bot reply/render, validation rejections. Emit at INFO so it shows on prod. A developer must reconstruct, button by button, what the person did and what the bot answered.
5. **No silent bot failure** — if a step hits an error after which the bot would otherwise stay silent: (a) reply with a clear bilingual fallback so the person is not left in confusing silence; (b) `logger.exception` at ERROR so `TelegramErrorHandler` forwards it to the error topic. See `error-handling.md` §3.

## HIGH
6. **Dev vs Prod** — `setup_logging(json_logs=not settings.debug)`. Dev: `ConsoleRenderer`, level DEBUG. Prod: `JSONRenderer`, level INFO (behavioural events are INFO → visible on prod). Never JSON in dev, never console in prod. Docker log rotation (`max-size`/`max-file` in compose) is MANDATORY — 100% capture fills disk otherwise (see `docker-patterns`).
7. **Correlation** — bind a per-flow `flow_run_id` at flow entry so all events of one submission group together.
8. **Stable event names** — snake_case verbs (`ad_lead_created`); names are analytics keys, renaming breaks dashboards. Maintain a registry in `docs/<project>/logging-events.md`.
9. **Consistent keys** — always `telegram_id`; add `manager_id`/`contact_id`/`lead_id` where relevant. One concept = one key name everywhere.
10. **Capture-layer split** — `BehaviourLogMiddleware` (dispatcher-level, after Lang/LoggingContext) logs RAW input (text/button/`content_type`); handlers log BUSINESS events (`ad_lead_created`). Never double-log the same fact.

## MEDIUM
11. **No secrets** — never log tokens, webhook secrets, passwords, API keys. (PII name/phone allowed per rule 2; secrets are NOT.)
12. **Log OR raise, not both** — mirror of `error-handling.md` §6. Log at the layer that handles.

## Enforcement
13. Rules without tests rot. A flow without both `*_started` AND `*_completed` events is rejected — a drift-lock test enumerates flow modules and asserts both events exist.

# Error Reporting

## Backend (TelegramErrorHandler)
- All `logger.error()` and `logger.critical()` calls auto-forwarded to Telegram error forum topic
- HTML formatting, 4000-char limit, duplicate suppression
- Setup in `main.py` lifespan (single process handles both Telegram webhook and API)

## Webapp Error Endpoint
- **POST /api/webapp/error** — accepts frontend JS error reports
- Auth: Telegram initData HMAC validation (same as form endpoints)
- Rate limit: 10 errors/min per user (in-memory TTLCache, 60s TTL)
- Payload: `{message: str, stack?: str, url?: str, contact_id?: int}`
- Response: `{"ok": true}` (200) or `{"detail": "rate_limit_exceeded"}` (429)
- Logging: `logger.error("webapp_error", message=..., stack=..., user_id=..., contact_id=...)`
- TelegramErrorHandler picks up the log and sends to error topic automatically

## Frontend Reporter (W11)
- `webapp/src/api/error.js` — `reportError(message, stack)` via fetch POST
- Connected to `window.onerror` + `unhandledrejection` listeners in `app.js`
- 5-second deduplication (same message), fire-and-forget
- Includes `contact_id` from URL params

# Security
## CRITICAL
1. **Never log PII** — no phone numbers, names, emails in logs; use only `contact_id`, `user_id`, `deal_id`
2. **CSV sanitization** — strip leading `=`, `+`, `-`, `@`, `\t`, `\r` from cell values (formula injection); enforce row/size limits on export
3. **Admin/manager verification** — always verify role via service layer, never trust client-provided role data
## HIGH
4. **Secrets in `.env` only** — bot token, webhook secrets, Gemini API key, Unitalk tokens; never hardcode; `.env` in `.gitignore`
5. **No SQL string interpolation** — use asyncpg parameterized queries (`$1` positional params); never f-strings in queries
6. **Rate limiting** — Telegram handler level for user-facing commands; middleware for webhook endpoints
7. **Webhook signature verification** — validate `X-Webhook-Secret` header before processing any webhook payload
## MEDIUM
8. **Input length limits** — enforce `max_length` on all user text inputs (names, notes, descriptions) via Pydantic `Field`
9. **Dependency audit** — periodic `pip-audit` or `safety check`; pin dependencies in `pyproject.toml`
10. **File upload validation** — validate MIME type and size before processing any user-uploaded files

# Dev Setup (Local Development)
## Prerequisites
- Python 3.13+, uv, Docker (for Postgres + Redis)
- A public HTTPS domain for the dev box (Telegram + Unitalk webhooks). The LAB/dev server uses `46-62-224-67.sslip.io` (sslip.io wildcard DNS → server IP → Caddy reverse-proxy → `localhost:8080`, auto Let's Encrypt). Set it via `DOMAIN` in `.env.test`. ngrok is gone.
- System locales (`ru_RU.UTF-8`, `uz_UZ.UTF-8`) are **no longer required** — the custom calendar renderer in `libs/telegram/calendar.py` uses hardcoded bilingual dictionaries.
## Running locally
1. Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
2. Caddy (already running on the server) reverse-proxies `https://{DOMAIN}` → `localhost:8080`.
3. On startup the bot registers its Telegram webhook at `https://{DOMAIN}/webhook/telegram`.
- Note: Postgres + Redis must be running. If not: `sudo systemctl start postgresql redis-server`
## Environment
- `.env.test` has `DEBUG=True`, local Postgres (`bots_dev`), local Redis (`localhost:6379/1`)
- `DOMAIN` in `.env.test` is the public host (e.g. `46-62-224-67.sslip.io`); the webhook URL is derived from it. No tunnel config.
## Testing
- `pytest tests/call_bot/ tests/libs/ tests/potential/` — test suite (~15s)
## Webhook endpoints (all via the public domain → Caddy)
- Telegram: `https://{DOMAIN}/webhook/telegram`
- Unitalk: `https://{DOMAIN}/webhook/unitalk` (dev = the `CALL_END_TEST` Unitalk webhook)
- Mini App: `https://{DOMAIN}/webapp`

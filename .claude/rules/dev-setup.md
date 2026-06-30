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
## Local Bot API server (dev — optional)
Only to test >20 MB files (УЗИ video) with on-disk paths like prod: a `telegram-bot-api --local`
container runs beside host uvicorn. The webhook is UNCHANGED (`DOMAIN` → Caddy → uvicorn :8080).
- `.env.test`: `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` (my.telegram.org),
  `LAB__BOT_API_BASE_URL=http://localhost:8081`, and set BOTH `TG_BOT_API_DIR` and
  `LAB__BOT_API_WORK_DIR` to the SAME absolute host path, `HOST_UID`/`HOST_GID` = your
  `id -u`/`id -g`. **The two dir vars MUST match** — else every intake parks (host must open &
  unlink the exact path `getFile` returns).
- One-time logOut (DEV token, NEVER prod): `curl ".../bot<DEV_TOKEN>/logOut"` — one-way for ~10 min.
- Up: `docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d`, then run uvicorn
  as usual. Teardown: same with `down`.
## Environment
- `.env.test` has `DEBUG=True`, local Postgres (`bots_dev`), local Redis (`localhost:6379/1`)
- `DOMAIN` in `.env.test` is the public host (e.g. `46-62-224-67.sslip.io`); the webhook URL is derived from it. No tunnel config.
## Testing
- `pytest tests/call_bot/ tests/libs/ tests/potential/` — test suite (~15s)
## Webhook endpoints (all via the public domain → Caddy)
- Telegram: `https://{DOMAIN}/webhook/telegram`
- Unitalk: `https://{DOMAIN}/webhook/unitalk` (dev = the `CALL_END_TEST` Unitalk webhook)
- Mini App: `https://{DOMAIN}/webapp`

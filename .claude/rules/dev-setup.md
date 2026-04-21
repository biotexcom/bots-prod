# Dev Setup (Local Development)
## Prerequisites
- Python 3.13+, uv, Docker (for Postgres + Redis)
- ngrok account with static domain (for Telegram + Unitalk webhooks)
- **ru_RU.UTF-8 + uz_UZ.UTF-8 system locales** (Phase S3 DatePicker localization). On Debian/Ubuntu: `sudo sed -i 's/^# *\(ru_RU.UTF-8 UTF-8\)/\1/; s/^# *\(uz_UZ.UTF-8 UTF-8\)/\1/' /etc/locale.gen && sudo locale-gen`. Without these, `aiogram_calendar.SimpleCalendar` falls back to English month/weekday names (functional but not fully bilingual). Title + cancel button stay in uz/ru via `_t(ru, uz)` regardless.
## Running locally
1. Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
2. Lifespan auto-starts ngrok tunnel (reads `CALL__NGROK_AUTH_TOKEN` + `CALL__NGROK_DOMAIN` from `.env.test`)
3. Bot receives Telegram updates via webhook through ngrok
- Note: Postgres + Redis must be running. If not: `sudo systemctl start postgresql redis-server`
## Environment
- `.env.test` has `DEBUG=True`, local Postgres (`bots_dev`), local Redis (`localhost:6379/1`)
- ngrok config: `CALL__NGROK_AUTH_TOKEN` and `CALL__NGROK_DOMAIN` in `.env.test`
- Lifespan auto-starts ngrok tunnel when `settings.debug` and `ngrok_auth_token` set
## Testing
- `pytest tests/call_bot/ tests/libs/` — call_bot test suite (~15s)
- `pytest tests/` — full suite (~50s, before merge to main only)
## Webhook endpoints (all through ngrok)
- Telegram: `https://{ngrok-domain}/webhook/telegram`
- Unitalk: `https://{ngrok-domain}/webhook/unitalk`
- Mini App: `https://{ngrok-domain}/webapp`
## Audio recorder (unitalk_recorder/)
1. Install deps once: `cd unitalk_recorder && pip install -r requirements.txt`
2. Edit `unitalk_recorder/.env.dev` — set `TELEGRAM_ID` to your Telegram ID
3. Start (while bot is running): `cd unitalk_recorder && python recorder.py`
4. Test: click "Call" in Telegram → recorder captures audio → saves JSON to `~/recordings/`
- Config reads `.env.dev` first (dev), then `.env` (prod). No manual env vars needed
- `parecord` required: `sudo apt install pulseaudio-utils`

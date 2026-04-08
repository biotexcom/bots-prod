# Dev Setup (Local Development)
## Prerequisites
- Python 3.13+, uv, Docker (for Postgres + Redis)
- ngrok account with static domain (for Telegram + Unitalk webhooks)
## Running locally
1. Start infrastructure: `docker compose -f deployment/call-bot/compose.yaml up -d postgres redis`
2. Set `ENV=test` in PyCharm run config or shell
3. Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
4. In another terminal: `ngrok http 8080 --domain=your-static-domain.ngrok-free.dev`
5. Bot receives Telegram updates via webhook through ngrok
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

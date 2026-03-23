# Phase 52: Production Deploy
## Goal
Split bot and webhook into separate containers, update .env format to match current `Settings` model (`CALL__` prefix), deploy to EC2 server.
## Current State
- **Server:** EC2 `bots-prod` (3.66.137.254), 916MB RAM, 4.3GB disk free
- **Deploy dir:** `/opt/bots-prod/` — compose.yaml + .env + Caddyfile
- **Running:** single `bot` container (`python main.py`) + Caddy
- **Image:** `ghcr.io/biotexcom/bots-prod:latest` built 2026-03-12 (before Phase 48 config refactor)
- **Server .env:** OLD format — `OWNER_GROUP_ID`, `SIP_LINE`, etc. (no `CALL__` prefix)
- **deploy.yml:** generates .env in OLD format, health check waits for `bot` container
- **Problem:** next deploy with current code will break — Settings expects `CALL__` prefix, server .env doesn't have it
## Changes
### 1. Dockerfile — remove HEALTHCHECK, add procps
**File:** `deployment/call-bot/Dockerfile`
`python:3.13-slim` does NOT include `pgrep` (needs `procps` package). Install alongside Pillow runtime deps.
```diff
-apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7
+apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 procps
```
Remove `HEALTHCHECK` directive — each service defines its own in compose.yaml.
Keep `STOPSIGNAL SIGINT` (correct for aiogram polling, webhook overrides in compose).
Keep `CMD ["python", "main.py"]` (default for bot, webhook overrides in compose).
### 2. compose.yaml — two services from one image
**File:** `deployment/call-bot/compose.yaml`
**bot service:**
- No `command:` (uses Dockerfile default `python main.py`)
- healthcheck: `pgrep -f 'python main.py'`
- STOPSIGNAL SIGINT from Dockerfile
- Memory limit: 512M (unchanged)
- No ports exposed
**webhook service (NEW):**
- Same image as bot
- `command: ["uvicorn", "call_bot.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]`
- healthcheck: HTTP GET `localhost:8080/health`
- `stop_signal: SIGTERM` (override Dockerfile's SIGINT — uvicorn uses SIGTERM)
- Memory limit: 512M
- Same security settings as bot (read_only, no-new-privileges, cap_drop ALL)
**Caddy:**
- `depends_on: webhook` (instead of bot) — Caddy proxies to webhook, not bot
### 3. Caddyfile — proxy to webhook
**File:** `deployment/call-bot/Caddyfile`
```diff
-    reverse_proxy bot:8080
+    reverse_proxy webhook:8080
```
### 4. deploy.yml — CALL__ prefix, SENTRY_DSN, webhook health check
**File:** `.github/workflows/deploy.yml`
**4a. Update Required Secrets comment** (documentation):
- Remove: `OWNER_GROUP_ID`, `OWNER_THREAD_ID`, `ERROR_TOPIC_ID`, `SIP_LINE`
- Add: `SENTRY_DSN`
- Keep names as-is in GitHub — just remap in .env generation
**4b. Update .env generation** — map GitHub Secret names → new env var names:
```bash
cat > .env << 'ENVEOF'
DEBUG=False
BOT_TOKEN=${{ secrets.BOT_TOKEN }}
SUPABASE_URL=${{ secrets.SUPABASE_URL }}
SUPABASE_KEY=${{ secrets.SUPABASE_KEY }}
REDIS_URL=${{ secrets.REDIS_URL }}
SENTRY_DSN=${{ secrets.SENTRY_DSN }}
CALL__TOPIC_GROUP_ID=${{ secrets.OWNER_GROUP_ID }}
CALL__TOPIC_THREAD_ID=${{ secrets.OWNER_THREAD_ID }}
CALL__ERROR_TOPIC_ID=${{ secrets.ERROR_TOPIC_ID }}
CALL__UNITALK_API_URL=${{ secrets.UNITALK_API_URL }}
CALL__UNITALK_API_TOKEN=${{ secrets.UNITALK_API_TOKEN }}
CALL__UNITALK_WEBHOOK_SECRET=${{ secrets.UNITALK_WEBHOOK_SECRET }}
CALL__SIP_LINE=${{ secrets.SIP_LINE }}
CALL__WEBHOOK_PORT=8080
CALL__AWS_TEXTRACT_ACCESS_KEY_ID=${{ secrets.AWS_TEXTRACT_ACCESS_KEY_ID }}
CALL__AWS_TEXTRACT_SECRET_ACCESS_KEY=${{ secrets.AWS_TEXTRACT_SECRET_ACCESS_KEY }}
CALL__AWS_TEXTRACT_REGION_NAME=eu-central-1
CALL__GEMINI_API_KEY=${{ secrets.GEMINI_API_KEY }}
DOMAIN=${{ secrets.DOMAIN }}
DUCKDNS_API_TOKEN=${{ secrets.DUCKDNS_API_TOKEN }}
ENVEOF
```
**4c. Update docker compose pull:**
```bash
docker compose pull bot webhook
```
**4d. Update health check step** — wait for `webhook` (not `bot`):
```bash
STATUS=$(docker compose ps webhook --format '{{.Health}}')
```
### 5. .env.example — current Settings format
**File:** `.env.example`
Rewrite to match `Settings` + `CallBotConfig` model. Remove obsolete vars (`OWNER_GROUP_ID`, `OWNER_THREAD_ID`, `TRAINEE_SIP_LINE`, `BOT_LANG`). Add `SENTRY_DSN`, all `CALL__*` vars.
### 6. GitHub Secrets — add SENTRY_DSN
**Manual step** (user does in GitHub UI):
- GitHub → Settings → Secrets → Actions → New repository secret
- Name: `SENTRY_DSN`
- Value: `https://85cd7780350fb58dca764243dbff6b7e@o4510794365337600.ingest.de.sentry.io/4510794381197392`
All other secrets already exist with old names — deploy.yml remaps them to new env var format.
### 7. supabase/migrations — commit 2 files
- `20260304130000_drop_orphaned_status_index.sql` — drops unused composite index
- `20260308100000_add_email_length_check.sql` — adds email length CHECK constraint
These are already applied to production DB. Committing for version control.
## Failure Modes
| Risk | Impact | Mitigation |
|------|--------|------------|
| .env variable name mismatch | Bot crashes on startup (`_check_prod_required` raises ValueError) | Verify all names match Settings model before deploy |
| Missing SENTRY_DSN secret | Sentry disabled (empty string = no-op) | Low impact, user adds manually |
| procps not installed | pgrep healthcheck fails → bot marked unhealthy (still runs) | Install procps in Dockerfile |
| Memory pressure (two Python processes) | OOM killer or swap thrashing | Bot ~98MB + webhook ~100MB + system ~200MB = ~400MB of 916MB. 500MB + swap headroom |
| Webhook slow to start | Caddy returns 502 during startup | `start_period: 30s` on webhook healthcheck, `required: false` on Caddy depends_on |
## Deploy Procedure
1. Commit all changes to `master`
2. User adds `SENTRY_DSN` secret in GitHub UI
3. Merge `master` → `main` (triggers CI)
4. CI builds image → pushes to GHCR → deploys to EC2
5. Verify on server (see checklist below)
## Verification Checklist
After deploy, SSH to `bots-prod` and run:
```bash
# 1. Both containers running?
docker compose ps
# Expected: bot (healthy), webhook (healthy), caddy (healthy)
# 2. Bot logs — no errors on startup?
docker compose logs bot --tail 30
# Expected: "bot_starting", "redis_connected", no ValueError/tracebacks
# 3. Webhook logs — uvicorn started?
docker compose logs webhook --tail 20
# Expected: "api_starting", "Uvicorn running on http://0.0.0.0:8080"
# 4. Webhook responds via Caddy (external)?
curl -s https://bots-prod.duckdns.org/health
# Expected: {"status":"ok"}
# 5. Memory usage acceptable?
free -h
docker stats --no-stream
# Expected: bot <256MB, webhook <256MB, available RAM >200MB
# 6. Send test message to bot in Telegram
# Expected: bot responds normally
```
## Rollback
If deploy fails:
```bash
# On server — revert to previous image
ssh bots-prod
cd /opt/bots-prod
# Restore old compose.yaml + .env (from git or backup)
docker compose down
# Manually restore old .env format + old compose.yaml
docker compose up -d
```
CI keeps previous image tagged by commit SHA in GHCR.
## Scope
Config/infra only. No Python code changes. No tests needed.
Minimal cycle: commit → push → verify on server.

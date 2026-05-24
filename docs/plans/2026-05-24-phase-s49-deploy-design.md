# S49-deploy — Docker + Claude CLI for Q&A Assistant

## Problem
Phase S49 code ready on master but can't work in production — Claude CLI not installed in Docker image, no auth, no qa-assistant directory inside container.

## What needs to happen

### 1. Dockerfile — install Node.js + Claude CLI

In runtime stage (after apt-get), add:
```dockerfile
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g @anthropic-ai/claude-code && \
    rm -rf /var/lib/apt/lists/*
```

After `COPY --link --from=build ...`, run setup script:
```dockerfile
RUN bash scripts/setup_qa_assistant.sh
```

Note: `read_only: true` in compose means runtime filesystem is read-only. But qa-assistant/ is baked into the image at build time — no problem. Claude CLI will need `/tmp` for runtime (already has `tmpfs: /tmp`).

### 2. compose.yaml — mount ~/.claude volume + env var

```yaml
services:
  api:
    volumes:
      - ./service_account.json:/app/service_account.json:ro
      - claude-auth:/home/app/.claude    # <-- ADD THIS
    environment:
      CALL__QA_PROJECT_PATH: /app/qa-assistant  # через .env
```

Add named volume:
```yaml
volumes:
  claude-auth:    # <-- ADD THIS
  caddy_data:
  caddy_config:
  pgdata:
  redis-data:
```

Named volume persists across deploys (container recreations). Not bind-mount from host — cleaner.

### 3. deploy.yml — add env var to .env generation

In the `cat > .env` block, add:
```
QA_PROJECT_PATH=/app/qa-assistant
```

No new GitHub Secrets needed — auth is via volume, not env vars.

### 4. Server — one-time setup (manual, after first deploy)

```bash
ssh bots-prod
cd /opt/bots-prod

# Enter running container
docker exec -it bots-prod-api-1 claude login

# Claude opens a URL — copy it, open in browser, authorize
# Token saved in /home/app/.claude inside the named volume
# Persists across redeploys
```

If token expires (~30 days), repeat `docker exec ... claude login`.

### 5. Structlog — add Q&A question/answer logging

In `qa/features/qa_assistant/handlers/handler.py`, change the final log line:
```python
# Before:
logger.info("qa_answer_sent", tid=telegram_id, length=len(final_text))

# After:
logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)
```

Logs go to stdout → journald (tag `bots-api`) → stored on server.
View: `journalctl -t bots-api | grep qa_answer_sent`

Full text — no truncation.

### 6. Structlog — demote qa_raw_line to debug

In `qa/services/qa_process_manager.py`, line with `qa_raw_line`:
```python
# Before:
logger.info("qa_raw_line", tid=telegram_id, line=line[:300])

# After:
logger.debug("qa_raw_line", tid=telegram_id, line=line[:300])
```

This logs every NDJSON line from Claude CLI stdout — hundreds per question. In production only `info`+ is visible, so these won't appear. When debugging: set log level to `debug` and all lines are visible.

### 7. `read_only: true` consideration

Container has `read_only: true`. Claude CLI needs to write:
- Session data → `/home/app/.claude` (named volume — OK)
- Temp files → `/tmp` (tmpfs — OK)
- Process stdout/stdin → pipes (no disk — OK)

No changes needed for read_only.

## Files affected

| File | Change |
|---|---|
| `deployment/Dockerfile` | Add nodejs + claude-code install + run setup script |
| `deployment/compose.yaml` | Add `claude-auth` volume, mount to `/home/app/.claude` |
| `.github/workflows/deploy.yml` | Add `QA_PROJECT_PATH=/app/qa-assistant` to .env |
| `qa/features/qa_assistant/handlers/handler.py` | Add question/answer text to structlog event |
| `qa/services/qa_process_manager.py` | Demote `qa_raw_line` from `info` to `debug` |

## Manual steps (not automated)

1. After first deploy: `docker exec -it bots-prod-api-1 claude login`
2. Every ~30 days if token expires: repeat login

## Risks

- Claude CLI adds ~100MB to Docker image (Node.js runtime)
- If Claude auth expires and nobody re-logins → Q&A returns "⚠️ Q&A недоступен" error (graceful, not crash)
- Max subscription has concurrent session limits (3-5 parallel) — enough for prototype

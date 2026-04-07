# Phase 78: Redis Docker Service + Connection Hardening — Design

## Goal
Add Redis as a local Docker service (matching the Postgres pattern from Phase 77b). Harden the Redis client connection.
No deployment in this phase — code only. Deploy happens in Phase 77c together with Postgres.
Redis migration script (SCAN → DUMP/RESTORE) is also Phase 77c scope.

## Current state
- Redis is remote (URL in `.env`)
- `InfraProvider.redis()` creates client with zero connection parameters (no timeout, no keepalive)
- `compose.yaml` has no Redis service
- Bot/API don't `depends_on` Redis
- Watchdog doesn't monitor Redis
- FSM storage, call state, trainee session, menu IDs — all in remote Redis

## Design decisions
1. **`noeviction` policy** — Redis stores stateful data (FSM, call state, session), not cache. Must never silently drop keys. OOM → error → alert via TelegramErrorHandler
2. **Hybrid persistence** (AOF + RDB preamble) — max 1s data loss on crash, fast restart via RDB base
3. **maxmemory 256mb, container 512M** — 2x ratio leaves room for fork/rewrite during persistence
4. **`backend` network only** — same as Postgres, no external access
5. **Connection hardening** — socket_timeout=5, socket_connect_timeout=10, socket_keepalive=True, health_check_interval=30
## Design decisions (continued)
6. **Remove stamina retry from Redis repos** — Redis moves from remote cloud to local Docker container (same host, Docker bridge). Same rationale as Phase 77a (asyncpg repos) — local connection pool handles reconnection. Webhook handlers keep explicit try/except at HTTP boundary
7. **`unlink()` instead of `delete()` for large keys** — `call:state:{tid}` hash can grow to 1000+ fields. `delete()` blocks Redis event loop; `unlink()` is O(1) keyspace removal with background memory free. Small keys (calling flag) stay with `delete()`
## Changes

### 1. Docker Compose (`deployment/call-bot/compose.yaml`)
Add `redis` service between `postgres` and `bot`:
```yaml
redis:
  image: redis:7-alpine
  restart: unless-stopped
  init: true
  read_only: true
  stop_grace_period: 10s
  security_opt:
    - no-new-privileges:true
  cap_drop:
    - ALL
  volumes:
    - redis-data:/data
  command: >
    redis-server
    --appendonly yes
    --appendfsync everysec
    --aof-use-rdb-preamble yes
    --save "60 1000"
    --maxmemory 256mb
    --maxmemory-policy noeviction
    --tcp-keepalive 300
    --timeout 0
    --loglevel warning
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 5s
    retries: 5
    start_period: 10s
  deploy:
    resources:
      limits:
        memory: 512M
      reservations:
        memory: 64M
  logging:
    driver: journald
    options:
      tag: "bots-redis"
  networks:
    - backend
```
Also:
- Add `redis-data:` to top-level `volumes`
- Add `depends_on: redis: condition: service_healthy` to `bot` and `api`
- Update watchdog `WATCH_CONTAINERS: "bot,api,postgres,caddy,redis"`

### 2. Connection hardening (`libs/providers/infra.py`)
```python
async def redis(self, settings: Settings) -> AsyncIterable[Redis]:
    client: Redis = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=10,
        socket_keepalive=True,
        health_check_interval=30,
    )
    yield client
    await client.aclose()
```

### 3. Environment files
- **`.env.example`** — add `REDIS_URL=redis://redis:6379/0`
- **`.env`** — unchanged now (remote Redis). Switched to `redis://redis:6379/0` during Phase 77c deploy
- **`.env.test`** — unchanged (`redis://localhost:6379/1`)

### 4. Remove stamina from Redis repositories
- `call_bot/repositories/redis_session.py` — remove `import stamina` + all 11 `@stamina.retry` decorators
- `call_bot/repositories/redis_call_state.py` — remove `import stamina` + all 9 `@stamina.retry` decorators
- Replace `delete()` → `unlink()` in `reset()` methods of both files (large key cleanup)

### 5. Rules updates
- **`main.md`** — "Environment files" section added (done during brainstorming)
- **`database.md`** — add Docker Redis section
- **`error-handling.md`** — update Redis stamina section (no retry for local Docker Redis)

## What this phase does NOT do
- No deployment (Phase 77c)
- No `.env` change on server (Phase 77c)
- No data migration execution (Phase 77c)
- No Redis migration script (Phase 77c)
- No Redis backup cron (future — not critical for 256MB ephemeral data)
- No Supabase removal (separate phase)

## Test plan
- Existing Redis tests pass unchanged (use FakeRedis, not real Redis)
- Local `docker compose up -d` → bot/API start → healthchecks pass

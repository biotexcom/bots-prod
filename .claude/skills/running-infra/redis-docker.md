# Redis Docker Deployment

## Contents

- [Production Compose Configuration](#production-compose-configuration)
- [Configuration Explained](#configuration-explained)
- [Application Connection](#application-connection)

## Production Compose Configuration

```yaml
services:
  redis:
    image: redis:8-alpine
    volumes:
      - redis-data:/data
    command: >
      redis-server
      --appendonly yes
      --appendfsync everysec
      --aof-use-rdb-preamble yes
      --save "60 1000"
      --maxmemory 256mb
      --maxmemory-policy allkeys-lru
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
    restart: unless-stopped
    networks:
      - backend
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  redis-data:
    driver: local
```

## Configuration Explained

### Persistence

Three modes, from fastest to safest:

| Mode | Config | Data Loss on Crash | Restart Speed |
|------|--------|--------------------|---------------|
| RDB only | `save "60 1000"` | Up to last snapshot interval | Fast (load binary) |
| AOF only | `appendonly yes --appendfsync everysec` | Up to 1 second | Slow (replay log) |
| **Hybrid (recommended)** | Both + `aof-use-rdb-preamble yes` | Up to 1 second | Fast (RDB base + AOF tail) |

**`--appendfsync` options:**
- `always` — fsync every write (safest, 10x slower)
- `everysec` — fsync every second (recommended balance)
- `no` — OS decides (~30s, fastest, most data loss risk)

**`--save "seconds changes"`** — create RDB snapshot after N seconds if at least M changes occurred. Multiple rules allowed. Set to `""` to disable RDB entirely.

### Memory

**`--maxmemory 256mb`** — hard limit for Redis data. Must be less than container memory limit (`deploy.resources.limits.memory`). Redis needs extra memory for:
- Fork for background save (up to 2x during RDB/AOF rewrite)
- Client output buffers
- Internal fragmentation

Rule of thumb: `maxmemory` ≤ 50% of container memory limit for safety.

**`--maxmemory-policy allkeys-lru`** — evict least recently used keys when maxmemory is reached. See SKILL.md section 13 for all policies.

### Networking

**`--tcp-keepalive 300`** — send TCP keepalive probes every 300 seconds. Detects dead connections that would otherwise hold pool slots indefinitely.

**`--timeout 0`** — disable idle client timeout (let keepalive handle dead connections instead). If set to non-zero, Redis closes connections after N seconds of inactivity — can break long-lived connections from your application.

### Healthcheck

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 10s      # check every 10s
  timeout: 5s        # fail if ping doesn't respond in 5s
  retries: 5         # unhealthy after 5 consecutive failures
  start_period: 10s  # grace period during startup
```

Services depending on Redis should use:
```yaml
depends_on:
  redis:
    condition: service_healthy
```

## Application Connection

### From Docker Compose service

```python
# In .env
REDIS_URL=redis://redis:6379/0

# redis-py connects via Docker DNS (service name = hostname)
client = Redis.from_url(settings.redis_url, decode_responses=True)
```

### From host machine (development)

```yaml
# Add port mapping for local development
services:
  redis:
    ports:
      - "6379:6379"  # ONLY for dev, remove in production
```

```python
# .env for local development
REDIS_URL=redis://localhost:6379/0
```

### Separate DB for testing

```python
# .env.test
REDIS_URL=redis://localhost:6379/1  # db=1 for test isolation
```

Note: Pub/Sub is global across databases — db isolation only works for data commands.

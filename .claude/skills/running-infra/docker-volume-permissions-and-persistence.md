# Volume permissions and data persistence

## Contents

- [6. Volume Permissions and UID/GID](#6-volume-permissions-and-uidgid)
- [7. Data Persistence Patterns](#7-data-persistence-patterns)

## 6. Volume Permissions and UID/GID

Container processes run as a specific UID/GID. Volume files must be accessible by that user. Five strategies:

### Strategy 1: Match UID (most common)

```dockerfile
RUN groupadd -g 1001 app && useradd -u 1001 -g app app
COPY --chown=1001:1001 . /app
USER 1001
```
```yaml
services:
  app:
    user: "1001:1001"
    volumes: [app-data:/app/data]
```

### Strategy 2: Pre-chown in Dockerfile

```dockerfile
RUN mkdir -p /app/data && chown -R 1001:1001 /app/data
USER 1001
```

### Strategy 3: Init container (shared volumes with different UIDs)

```yaml
services:
  init-permissions:
    image: alpine
    command: chown -R 1001:1001 /data
    volumes: [pgdata:/data]
    user: root
  app:
    depends_on:
      init-permissions: { condition: service_completed_successfully }
    user: "1001:1001"
    volumes: [pgdata:/data]
```

### Strategy 4: gosu entrypoint

```sh
#!/bin/sh
chown -R app:app /app/data
exec gosu app "$@"
```

### Strategy 5: Named volume copy-up

First mount of named volume copies image content (including ownership). Happens once -- subsequent mounts use existing content. Works automatically for official images (postgres, redis).

**Best practice:** Strategy 1 for most cases. Strategy 3 for shared volumes.

## 7. Data Persistence Patterns

### PostgreSQL

```yaml
services:
  postgres:
    image: postgres:18
    shm_size: 256mb                  # CRITICAL for PG shared memory
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./postgres/init:/docker-entrypoint-initdb.d:ro
    environment:
      POSTGRES_DB: mydb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    command: >
      -c shared_buffers=128MB
      -c effective_cache_size=384MB
      -c work_mem=4MB
      -c maintenance_work_mem=64MB
      -c max_connections=100
      -c log_min_duration_statement=200
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d mydb"]
      interval: 5s
      timeout: 3s
      retries: 5
    secrets: [db_password]
secrets:
  db_password:
    file: ./secrets/db_password.txt
volumes:
  pgdata:
```

- `shm_size: 256mb` -- default 64MB causes crashes under load
- Init scripts in `/docker-entrypoint-initdb.d/` run only on first start (empty data volume)
- Tune `shared_buffers` to ~25% of container memory limit

### Redis

| Feature | AOF (append-only file) | RDB (snapshot) |
|---|---|---|
| Durability | Every write (configurable) | Point-in-time snapshots |
| Recovery speed | Slower (replays log) | Fast (loads binary snapshot) |
| File size | Larger (append log) | Compact (compressed binary) |
| CPU impact | Lower (append) | Higher (periodic fork) |
| Data loss window | ~1s (appendfsync everysec) | Minutes (last snapshot) |
| Recommended for | Data you cannot lose | Caches, secondary data |

```yaml
services:
  redis:
    image: redis:8-alpine
    command: >
      redis-server --appendonly yes --appendfsync everysec
      --maxmemory 128mb --maxmemory-policy allkeys-lru
      --save 900 1 --save 300 10
    volumes: [redis-data:/data]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
```

**AOF + RDB together** (recommended): AOF for durability, RDB for fast restarts. Redis loads AOF on startup, uses RDB as fallback.

### MySQL / MongoDB

```yaml
# MySQL
mysql:
  image: mysql:lts
  volumes:
    - mysql-data:/var/lib/mysql
    - ./mysql/init:/docker-entrypoint-initdb.d:ro
  environment:
    MYSQL_ROOT_PASSWORD_FILE: /run/secrets/mysql_root

# MongoDB
mongo:
  image: mongo:8
  volumes: [mongo-data:/data/db, mongo-config:/data/configdb]
  command: --wiredTigerCacheSizeGB 0.5
```

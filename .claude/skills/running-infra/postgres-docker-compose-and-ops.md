# The full Postgres compose example, performance and backup in Docker

## Contents

- [Full Docker Compose Example](#full-docker-compose-example)
- [Performance in Docker](#performance-in-docker)
- [Backup in Docker](#backup-in-docker)

## Full Docker Compose Example

```yaml
services:
  postgres:
    image: postgres:18
    restart: unless-stopped
    shm_size: 256mb
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: callbot
      # PG18: checksums are ON by default — no POSTGRES_INITDB_ARGS needed
    volumes:
      - pgdata:/var/lib/postgresql          # PG18: parent dir, not /data
      - ./postgres/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d callbot"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    ports:
      - "127.0.0.1:5432:5432"
    deploy:
      resources:
        limits:
          memory: 1g
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  bot:
    build: .
    restart: unless-stopped
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql://app:${POSTGRES_PASSWORD}@postgres:5432/callbot

  api:
    build: .
    command: ["uvicorn", "api_main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
    restart: unless-stopped
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql://app:${POSTGRES_PASSWORD}@postgres:5432/callbot
    ports:
      - "127.0.0.1:8000:8000"

volumes:
  pgdata:
    driver: local
```

### Key patterns

- `depends_on` with `condition: service_healthy` — app waits for PG
- `shm_size: 256mb` — prevents "could not resize shared memory" errors (1.5-2x `shared_buffers`)
- `ports: "127.0.0.1:5432:5432"` — localhost only, not `0.0.0.0`
- `deploy.resources.limits.memory` — prevents container from consuming all host RAM
- `logging` with `max-size` — prevents Docker logs filling disk
- volume at `/var/lib/postgresql` (PG18 parent) — NOT `/data`; wrong path = silent data loss
- data checksums (corruption detection) are ON by default in PG18 — no init arg required

## Performance in Docker

### Memory configuration

```yaml
command:
  - -c shared_buffers=256MB       # 25% of container memory limit
  - -c effective_cache_size=768MB  # 75% of container memory limit
  - -c work_mem=4MB               # per-operation sort/hash memory
  - -c maintenance_work_mem=64MB   # for VACUUM, CREATE INDEX
  - -c max_connections=100
  - -c random_page_cost=1.1       # SSD storage
```

For 1GB container: `shared_buffers=256MB`, `effective_cache_size=768MB`, `shm_size=384mb`.

### tmpfs for test databases

```yaml
services:
  test-postgres:
    image: postgres:18
    tmpfs:
      - /var/lib/postgresql        # PG18: parent covers the 18/docker subdir
    environment:
      POSTGRES_PASSWORD: test
```

Blazing fast, data lost on container stop. Perfect for CI/test. (On PG18 the tmpfs must cover the
parent dir so the version-specific `PGDATA` subdir lives in RAM too.)

## Backup in Docker

### Manual pg_dump

```bash
docker exec postgres pg_dump -U app -d callbot -Fc > backup_$(date +%F).dump
docker exec postgres pg_dump -U app -d callbot -n call_bot -Fc > call_bot_$(date +%F).dump
```

### Restore

```bash
docker exec -i postgres pg_restore -U app -d callbot --clean --if-exists < backup.dump
```

### Automated backup cron

```bash
#!/bin/bash
BACKUP_DIR="/backups/postgres"
KEEP_DAYS=7
TIMESTAMP=$(date +%F_%H%M%S)

docker exec postgres pg_dump -U app -d callbot -Fc > "$BACKUP_DIR/callbot_${TIMESTAMP}.dump"
find "$BACKUP_DIR" -name "*.dump" -mtime +$KEEP_DAYS -delete
```

Cron: `0 3 * * * /opt/scripts/pg_backup.sh >> /var/log/pg_backup.log 2>&1`

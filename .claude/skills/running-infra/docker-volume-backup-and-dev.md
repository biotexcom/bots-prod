# Volume backup, cross-platform notes and development patterns

## Contents

- [8. Volume Backup Strategies](#8-volume-backup-strategies)
- [9. Cross-Platform Issues](#9-cross-platform-issues)
- [10. Development Patterns](#10-development-patterns)

## 8. Volume Backup Strategies

### PostgreSQL dump (logical backup)

```bash
# Dump (custom format = compressed)
docker compose exec -T postgres pg_dump -U app -Fc mydb > backup.dump
# Dump specific schema
docker compose exec -T postgres pg_dump -U app -n call_bot mydb > call_bot.sql
# Restore
docker compose exec -T postgres pg_restore -U app -d mydb backup.dump
```

### Volume tar backup (any volume)

```bash
# Backup
docker run --rm -v pgdata:/data:ro -v $(pwd)/backups:/backup \
    alpine tar czf /backup/pgdata-$(date +%Y%m%d-%H%M%S).tar.gz -C /data .
# Restore
docker run --rm -v pgdata:/data -v $(pwd)/backups:/backup \
    alpine sh -c "cd /data && tar xzf /backup/pgdata-20260407.tar.gz"
```

### Automated backup cron script

```bash
#!/bin/bash
# /opt/scripts/backup-pg.sh
set -euo pipefail
BACKUP_DIR="/backups/postgres"
RETENTION_DAYS=7
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "$BACKUP_DIR"

docker compose -f /opt/app/compose.yaml exec -T postgres \
    pg_dump -U app -Fc mydb > "$BACKUP_DIR/mydb-$TIMESTAMP.dump"

find "$BACKUP_DIR" -name "*.dump" -mtime +$RETENTION_DAYS -delete
```

```cron
0 3 * * * root /opt/scripts/backup-pg.sh >> /var/log/pg-backup.log 2>&1
```

### S3 offsite backup

```bash
aws s3 cp "$BACKUP_FILE" "s3://my-backups/postgres/mydb-$TIMESTAMP.dump" \
    --storage-class STANDARD_IA
```

### Verify backups

```bash
docker run --rm -d --name verify-db -e POSTGRES_PASSWORD=test postgres:18
docker exec -i verify-db pg_restore -U postgres -d postgres --clean < backup.dump
docker exec verify-db psql -U postgres -c "SELECT count(*) FROM call_bot.contacts;"
docker rm -f verify-db
```

## 9. Cross-Platform Issues

### macOS (Docker Desktop)

Docker Desktop runs Linux in a VM. File sharing adds overhead:

| Backend | Perf vs native | Notes |
|---|---|---|
| VirtioFS (4.15+) | ~70-80% | Best option, default on modern Docker Desktop |
| gRPC-FUSE | ~30-50% | Legacy, avoid |
| osxfs | ~20-30% | Deprecated |

**Mitigation:** use named volumes for heavy dependency dirs:

```yaml
volumes:
  - .:/app                           # bind mount for source (tolerable)
  - node_modules:/app/node_modules   # named volume for deps (fast)
  - venv:/app/.venv                  # named volume for Python deps
```

### Linux

Native filesystem for both named volumes and bind mounts -- no performance difference, no VM overhead, direct UID/GID mapping.

### Windows (WSL2)

- WSL2 filesystem (`/home/...`): near-native performance
- Windows filesystem (`/mnt/c/...`): very slow (9p protocol) -- **always keep projects inside WSL2**

## 10. Development Patterns

### Bind mount + anonymous volume for dependencies

```yaml
services:
  app:
    build: .
    volumes:
      - .:/app                    # source code -- live reload
      - /app/.venv                # anonymous volume preserves container's .venv
      - /app/node_modules         # anonymous volume preserves node_modules
    command: uvicorn main:app --reload --host 0.0.0.0
```

The anonymous volume (`/app/.venv` without source) prevents the bind mount from shadowing the container's installed dependencies.

### Compose Watch (Docker Compose 2.22+)

```yaml
services:
  app:
    develop:
      watch:
        - action: sync               # file changes synced to container
          path: ./src
          target: /app/src
        - action: rebuild             # triggers full rebuild
          path: ./pyproject.toml
        - action: sync+restart        # sync + restart process
          path: ./config
          target: /app/config
```

| Feature | Bind Mount | Compose Watch |
|---|---|---|
| File sync | Instant | Near-instant (inotify) |
| Rebuild trigger | Manual | Automatic on deps change |
| macOS perf | Slow for large trees | Better (selective sync) |
| Granularity | Entire directory | Per-path actions |

### Dev vs prod volume strategy

```yaml
# compose.yaml (base -- production)
services:
  app:
    image: myapp:latest
  postgres:
    volumes: [pgdata:/var/lib/postgresql/data]

# compose.override.yaml (auto-loaded in dev)
services:
  app:
    build: .
    volumes: [.:/app, /app/.venv]
    command: uvicorn main:app --reload --host 0.0.0.0
  postgres:
    ports: ["5432:5432"]
```

```bash
docker compose up                       # dev (auto-loads override)
docker compose -f compose.yaml up -d    # prod (skips override)
```

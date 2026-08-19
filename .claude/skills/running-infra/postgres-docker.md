# Docker + PostgreSQL

## Contents

- [postgres:18 Image](#postgres18-image)
- [Volumes](#volumes)
- [Healthcheck](#healthcheck)
- [Init Scripts (`/docker-entrypoint-initdb.d/`)](#init-scripts-docker-entrypoint-initdbd)

## postgres:18 Image

### Tags

| Tag | Base | Size | Use |
|-----|------|------|-----|
| `18` / `18.x` | Debian Trixie | ~440MB | Default. Full tooling, locale support |
| `18-alpine` | Alpine | ~250MB | Smaller, musl libc (watch compatibility) |

Pin to major version (`postgres:18`) for security patches. Pin exact (`postgres:18.4`) for reproducibility.

**Data checksums are ON by default in PG18** — no need to pass `--data-checksums` in
`POSTGRES_INITDB_ARGS` anymore (it's a no-op). Overhead is typically <2%.

### Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `POSTGRES_PASSWORD` | **Yes** | — | Superuser password |
| `POSTGRES_USER` | No | `postgres` | Superuser name |
| `POSTGRES_DB` | No | = POSTGRES_USER | Default database |
| `POSTGRES_INITDB_ARGS` | No | — | Extra initdb args (e.g., `--data-checksums`) |

Docker secrets: `POSTGRES_PASSWORD_FILE: /run/secrets/pg_password`.

## Volumes

### Named volumes (recommended)

```yaml
services:
  postgres:
    image: postgres:18
    volumes:
      - pgdata:/var/lib/postgresql        # PG18: mount the PARENT dir

volumes:
  pgdata:
    driver: local
```

**PG18 breaking change — read this before upgrading:**
The official image moved `PGDATA` to a **version-specific subdirectory**:
`/var/lib/postgresql/18/docker` (was `/var/lib/postgresql/data`). This lets `pg_upgrade --link`
work across majors inside one volume, but it breaks the old mount point:
- **PG18+**: mount the volume at the parent `/var/lib/postgresql` — Docker then creates
  `18/docker`, `19/docker`, … inside your volume. (Or set `PGDATA` explicitly and mount there.)
- **A volume still mounted at `/var/lib/postgresql/data`** makes PG18 write its data OUTSIDE the
  volume: **silent data loss**, and `initdb` re-runs on every container start (the only visible
  clue is `initdb` in the logs). Watch for this when bumping a compose file from 17 to 18.
- **PG17 and below**: mount at `/var/lib/postgresql/data` (unchanged).

**Other rules:**
- Named volumes persist through `docker compose down`. Only `-v` removes them
- **Never bind-mount data dir on macOS** — use named volumes (VirtioFS/osxfs too slow for DB)

## Healthcheck

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U app -d callbot"]
  interval: 10s
  timeout: 5s
  retries: 5
  start_period: 30s
```

| Parameter | Value | Meaning |
|-----------|-------|---------|
| `interval` | 10s | Time between checks |
| `timeout` | 5s | Max time per check |
| `retries` | 5 | Failures before "unhealthy" |
| `start_period` | 30s | Grace period on startup |

## Init Scripts (`/docker-entrypoint-initdb.d/`)

Run **only on first startup** (empty data directory). Alphabetical order. As `POSTGRES_USER`.

```
postgres/init/
  01-create-schemas.sql
  02-create-extensions.sql
  03-seed-data.sql
```

### Example: 01-create-schemas.sql

```sql
CREATE SCHEMA IF NOT EXISTS call_bot;
CREATE SCHEMA IF NOT EXISTS visa_bot;

-- Default privileges for objects created by superuser
ALTER DEFAULT PRIVILEGES IN SCHEMA call_bot
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app;
ALTER DEFAULT PRIVILEGES IN SCHEMA call_bot
    GRANT USAGE ON SEQUENCES TO app;
```

### Shell scripts for variable substitution

```bash
#!/bin/bash
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE SCHEMA IF NOT EXISTS call_bot;
EOSQL
```

### Gotcha: scripts don't re-run

If init fails partway, restarting won't re-run scripts (data dir exists). Must `docker compose down -v` to force re-init.

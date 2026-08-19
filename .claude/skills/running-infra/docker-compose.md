# Docker Compose Reference

## Contents

- [1. File Naming and Top-Level Structure](#1-file-naming-and-top-level-structure)
- [2. Service Definitions](#2-service-definitions)
- [3. depends_on with Conditions](#3-depends-on-with-conditions)
- [4. Healthchecks](#4-healthchecks)

## 1. File Naming and Top-Level Structure

Preferred filename: `compose.yaml` (Docker Compose V2 standard).
Legacy `docker-compose.yml` still works but is deprecated.
The `version` key is obsolete — omit it entirely.

```yaml
name: my-project          # optional, defaults to directory name

services:                  # container definitions (required)
networks:                  # custom networks
volumes:                   # named volumes
configs:                   # config objects (Swarm or compose 2.23+)
secrets:                   # sensitive data
```

`name` sets the project name (used as prefix for containers, networks, volumes).
Override with `COMPOSE_PROJECT_NAME` env var or `docker compose -p <name>`.

## 2. Service Definitions

### Build

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      target: production        # multi-stage target
      args:
        PYTHON_VERSION: "3.13"
      cache_from:
        - type=registry,ref=ghcr.io/org/app:cache
    image: ghcr.io/org/app:latest  # tag built image
```

When both `build` and `image` are specified, Compose builds and tags with that image name.

### Image only (no build)

```yaml
services:
  postgres:
    image: postgres:18-alpine
```

### container_name

```yaml
services:
  bot:
    container_name: call-bot  # fixed name, prevents scaling
```

Caveat: `container_name` prevents `--scale` (names must be unique). Omit for scalable services.

### command and entrypoint

```yaml
services:
  api:
    entrypoint: ["python", "-m"]           # overrides ENTRYPOINT
    command: ["uvicorn", "app:create_app", "--factory", "--host", "0.0.0.0"]
```

Shell form (`command: python app.py`) runs under `/bin/sh -c` — avoid for signal handling.
Exec form (`command: ["python", "app.py"]`) runs directly — PID 1 receives signals correctly.

### init

```yaml
services:
  bot:
    init: true  # tini as PID 1 — proper signal forwarding + zombie reaping
```

Always use `init: true` for Python apps that spawn subprocesses.

### restart

```yaml
services:
  bot:
    restart: unless-stopped  # survives daemon restart, respects manual stop
```

| Policy | Behavior |
|--------|----------|
| `no` | Never restart (default) |
| `always` | Always restart, including after daemon restart |
| `unless-stopped` | Like `always`, but not if manually stopped |
| `on-failure[:max]` | Only on non-zero exit, optional max retries |

## 3. depends_on with Conditions

```yaml
services:
  bot:
    depends_on:
      postgres:
        condition: service_healthy              # wait for healthcheck to pass
      migrate:
        condition: service_completed_successfully  # wait for exit 0
      redis:
        condition: service_healthy
        required: false                         # bot starts even if redis fails
```

| Condition | Meaning |
|-----------|---------|
| `service_started` | Default. Container started (not necessarily ready) |
| `service_healthy` | Healthcheck passing. Requires `healthcheck` on target |
| `service_completed_successfully` | Exited with code 0. For init/migration containers |

`required: false` (Compose 2.20+) — dependency is optional; failure does not block dependent.

## 4. Healthchecks

### Parameters

| Parameter | Default | Recommended |
|-----------|---------|-------------|
| `interval` | 30s | 10s |
| `timeout` | 30s | 5s |
| `retries` | 3 | 5 |
| `start_period` | 0s | 30s (DB), 10s (Redis/HTTP) |
| `start_interval` | 5s | 5s (Docker 25+, checks during start_period) |

### Common healthcheck commands

| Service | Test command |
|---------|-------------|
| PostgreSQL | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` |
| Redis | `redis-cli ping \| grep -q PONG` |
| HTTP (curl) | `curl -f http://localhost:8000/health` |
| HTTP (python) | `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"` |
| Caddy | `caddy validate --config /etc/caddy/Caddyfile` |
| Generic TCP | `bash -c '</dev/tcp/localhost/5432'` |

### Examples

```yaml
services:
  postgres:
    image: postgres:18-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $POSTGRES_USER -d $POSTGRES_DB"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
      start_interval: 5s

  redis:
    image: redis:8-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
```

`CMD-SHELL` runs through `/bin/sh -c` (supports pipes, env vars).
`CMD` runs directly (no shell — use for simple commands).

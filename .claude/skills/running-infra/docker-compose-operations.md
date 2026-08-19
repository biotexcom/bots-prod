# Compose watch mode and the command quick reference

## Contents

- [12. Watch Mode (Compose 2.22+)](#12-watch-mode-compose-222)
- [13. Init Containers (Migration Pattern)](#13-init-containers-migration-pattern)
- [14. Scaling](#14-scaling)
- [15. Quick Reference Commands](#15-quick-reference-commands)

## 12. Watch Mode (Compose 2.22+)

```yaml
services:
  api:
    build:
      context: .
      target: development
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - "**/__pycache__"
            - "**/*.pyc"

        - action: sync+restart
          path: ./config
          target: /app/config

        - action: rebuild
          path: pyproject.toml

        - action: sync+exec
          path: ./src/static
          target: /app/static
          exec:
            command: python manage.py collectstatic --noinput
```

| Action | Behavior |
|--------|----------|
| `sync` | Copy changed files into running container (no restart) |
| `sync+restart` | Copy files, then restart container |
| `rebuild` | Rebuild image and recreate container |
| `sync+exec` | Copy files, then run a command inside container |

Start with: `docker compose watch` or `docker compose up --watch`.

## 13. Init Containers (Migration Pattern)

```yaml
services:
  migrate:
    image: myapp:latest
    command: ["python", "db/migrate.py"]
    depends_on:
      postgres:
        condition: service_healthy
    restart: "no"                         # run once, exit

  api:
    image: myapp:latest
    command: ["uvicorn", "app:create_app", "--factory", "--host", "0.0.0.0"]
    depends_on:
      postgres:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully

  postgres:
    image: postgres:18-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
```

Flow: postgres starts -> healthcheck passes -> migrate runs -> exits 0 -> api starts.
If migrate exits non-zero, api never starts.

## 14. Scaling

### Static replicas

```yaml
services:
  worker:
    image: myworker:latest
    deploy:
      replicas: 3
```

### Dynamic scaling

```bash
docker compose up -d --scale worker=5
```

Requirements for scaling:
- No `container_name` (names must be unique)
- No fixed `ports` host binding (use range or omit host port)

```yaml
services:
  worker:
    image: myworker:latest
    ports:
      - "8000-8010:8000"    # host port range for scaled instances
    # OR omit ports entirely for internal-only services
```

## 15. Quick Reference Commands

### Lifecycle

```bash
# Start (detached, clean up removed services)
docker compose up -d --remove-orphans

# Recreate specific service without affecting dependencies
docker compose up -d --force-recreate --no-deps api

# Stop and remove containers (default 10s timeout)
docker compose down --timeout 30

# Stop, remove containers AND volumes (DATA LOSS)
docker compose down -v

# Pull latest images before starting
docker compose pull && docker compose up -d
```

### Debugging

```bash
# Follow logs for specific services, last 100 lines
docker compose logs -f --tail 100 bot api

# Show timestamps
docker compose logs -f -t bot

# Run command in running container
docker compose exec bot python -c "print('hello')"

# Run command in new container (does not require running service)
docker compose run --rm bot python -c "print('hello')"

# Service status
docker compose ps
docker compose ps --format json

# Top processes
docker compose top
```

### Build

```bash
# Build all services
docker compose build

# Build without cache
docker compose build --no-cache

# Build specific service with progress
docker compose build --progress=plain api
```

### Maintenance

```bash
# Scale workers
docker compose up -d --scale worker=3

# Restart single service
docker compose restart api

# Pause/unpause (SIGSTOP/SIGCONT)
docker compose pause api
docker compose unpause api

# View compose config (resolved, merged)
docker compose config

# List images used
docker compose images

# Remove stopped containers
docker compose rm -f

# Copy files from container
docker compose cp bot:/app/logs ./local-logs
```

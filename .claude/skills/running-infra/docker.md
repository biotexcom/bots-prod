# Docker & Docker Compose Patterns

## Contents

- [CRITICAL](#critical)
- [HIGH](#high)

Comprehensive Docker patterns for Python backend projects. Covers Dockerfile best practices, Compose configuration, container lifecycle, logging, and Python-specific deployment patterns.

For Docker networking and ready-to-use container images (postgres, redis, caddy, etc.) -> `docker-net.md`
For PostgreSQL-specific Docker setup -> `postgres-docker.md`
For async Python patterns (signal handling, TaskGroup) -> `.claude/skills/writing-python/async.md`

## CRITICAL

### 1. Multi-stage builds — separate build from runtime
Builder stage installs compilers, headers, uv/pip. Runtime stage copies only the built artifacts. Reduces image size by 50-80% and eliminates build tools from attack surface.
```dockerfile
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

FROM python:3.14-slim
COPY --link --from=build --chown=1001:1001 /app .
```
-> `docker-dockerfile.md`

### 2. Exec form for ENTRYPOINT/CMD — never shell form
Shell form wraps in `/bin/sh -c`, making sh PID 1. Signals (SIGTERM from `docker stop`) go to sh, not your app. Result: no graceful shutdown, SIGKILL after 10s.
```dockerfile
CMD ["python", "main.py"]           # CORRECT — python is PID 1
# CMD python main.py               # WRONG — sh is PID 1
```
-> `docker-lifecycle.md`

### 3. Healthchecks + depends_on service_healthy
Without healthcheck, `depends_on` only waits for container start, not service readiness. PostgreSQL may take 5-30s after container start to accept connections.
```yaml
postgres:
  healthcheck:
    test: ["CMD-SHELL", "pg_isready -U app -d mydb"]
    interval: 10s
    timeout: 5s
    retries: 5
    start_period: 30s
bot:
  depends_on:
    postgres:
      condition: service_healthy
```
-> `docker-compose.md`

### 4. Named volumes for all persistent data
Container writable layer uses copy-on-write (overlay2) — slow for databases, lost on `docker rm`. Named volumes bypass overlay2, persist through `docker compose down` (only `-v` removes them).
```yaml
volumes:
  pgdata:
  redis-data:
```
-> `docker-volumes.md`

### 5. Non-root user in production images
Root inside container = root on host if container escape occurs. Create app user with fixed UID, switch after all privileged operations.
```dockerfile
RUN groupadd -g 1001 app && useradd -u 1001 -g app -d /app -s /bin/false app
COPY --link --from=build --chown=1001:1001 /app .
USER app
```
-> `docker-dockerfile.md`

### 6. Log rotation — prevent disk exhaustion
Docker `json-file` driver has NO default rotation. Without limits, logs fill the disk. Always configure explicit rotation regardless of driver. Use `x-logging` extension for DRY — every service inherits it.
```yaml
# json-file (default driver) — MUST set max-size/max-file
x-logging: &logging
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "3"

# journald (systemd servers) — rotation via journald.conf, but ALSO set json-file fallback in x-logging
# journald alternative:
#   logging:
#     driver: journald
#     options:
#       tag: "{{.Name}}"
```
When using `journald`, still define `x-logging` with `json-file` rotation as a shared anchor — it documents the rotation policy and makes switching drivers trivial. In compose output, always include explicit `max-size`/`max-file` in at least one place.
-> `docker-logging.md`

## HIGH

### 7. Layer caching — lockfile before source code
Docker caches each layer. Changing source code invalidates all subsequent layers. Copy lockfile first, install deps, then copy source — deps layer stays cached across code changes.
```dockerfile
COPY uv.lock pyproject.toml ./     # changes rarely
RUN uv sync --locked --no-dev      # cached if lockfile unchanged
COPY . .                           # changes every commit
```
-> `docker-dockerfile.md`

### 8. python:X.Y-slim — not alpine, not full
`slim` (Debian, ~45MB) has glibc — prebuilt manylinux wheels work. Alpine (~17MB) uses musl — breaks NumPy, cryptography, Pillow. Full (~350MB) includes gcc, make — unnecessary attack surface. Pin codename: `python:3.14-slim-trixie` — bare `slim` follows Debian's current default, so check the [tag list](https://hub.docker.com/_/python/tags?name=3.14-slim).
-> `docker-python.md`

### 9. Restart policy: unless-stopped for production
Restarts on crash and daemon restart, but respects manual `docker stop`. `always` restarts even after manual stop. `on-failure[:max]` for workers/batch jobs.
```yaml
restart: unless-stopped
```
-> `docker-lifecycle.md`

### 10. Graceful shutdown — stop_grace_period + signal handling
Docker sends SIGTERM, waits grace period (default 10s), then SIGKILL. Set `stop_grace_period` > app drain time. For uvicorn: `--timeout-graceful-shutdown` < `stop_grace_period`.
```yaml
stop_grace_period: 30s
```
-> `docker-lifecycle.md`

### 11. tini / init: true — PID 1 signal forwarding + zombie reaping
PID 1 in Linux has special behavior: no default signal handlers, must reap zombies. tini is a minimal init that handles both.
```yaml
services:
  bot:
    init: true    # Docker injects tini automatically
```
-> `docker-lifecycle.md`

### 12. BuildKit cache mounts for package managers
`--mount=type=cache` persists package caches across builds without baking into layers. 10x+ faster rebuilds. Works for uv, pip, apt.
```dockerfile
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev
```
-> `docker-dockerfile.md`

### 13. Security hardening — read_only + cap_drop + no-new-privileges
```yaml
read_only: true
security_opt: ["no-new-privileges:true"]
cap_drop: ["ALL"]
tmpfs: ["/tmp:mode=1777,size=64m"]
```
-> `docker-lifecycle.md`

### 14. Resource limits on every container
Without limits, one runaway container consumes all host RAM → OOM kills other containers.
```yaml
deploy:
  resources:
    limits:
      memory: 512M
      cpus: "1.0"
      pids: 100
    reservations:
      memory: 128M
```
-> `docker-lifecycle.md`

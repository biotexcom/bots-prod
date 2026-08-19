# Docker operational practices and the detailed references

## MEDIUM

### 15. .dockerignore — exclude .git, tests, .env
Reduces build context, speeds up builds, prevents secrets from leaking into images.
-> `docker-dockerfile.md`

### 16. PYTHONUNBUFFERED=1 + UV_COMPILE_BYTECODE=1
`PYTHONUNBUFFERED=1` ensures logs appear immediately in `docker logs`. `UV_COMPILE_BYTECODE=1` precompiles .pyc in builder for fast startup.
-> `docker-python.md`

### 17. uv as Docker package manager — 10-100x faster than pip
```dockerfile
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
```
-> `docker-python.md`

### 18. Compose profiles — dev/test/monitoring separation
```yaml
services:
  grafana:
    profiles: [monitoring]
# docker compose --profile monitoring up
```
-> `docker-compose.md`

### 19. Compose watch — hot reload for development
```yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app/src
    - action: rebuild
      path: pyproject.toml
```
-> `docker-compose.md`

### 20. YAML anchors and x- extensions — DRY compose files
```yaml
x-logging: &logging
  logging:
    driver: json-file
    options: { max-size: "10m", max-file: "3" }

services:
  bot:
    <<: *logging
```
-> `docker-compose.md`

### 21. systemd service for auto-start on boot
```ini
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/docker compose up -d --remove-orphans
ExecStop=/usr/bin/docker compose down --timeout 30
```
-> `docker-lifecycle.md`

### 22. Weekly cleanup — prevent disk bloat
```bash
docker image prune -a -f --filter "until=168h"
docker builder prune -f --filter "until=168h"
```
-> `docker-lifecycle.md`

### 23. Secrets via BuildKit mounts — never bake in image
`--mount=type=secret` is available only during one RUN instruction. Never in any layer, never in `docker history`.
-> `docker-dockerfile.md`

### 24. Volume backup strategies
Database dumps (pg_dump), tar backups via helper container, automated cron scripts with rotation.
-> `docker-volumes.md`

### 25. Dev vs prod Dockerfile — multi-stage targets
```dockerfile
FROM base AS dev
CMD ["uvicorn", "app:create_app", "--reload"]

FROM base AS prod
CMD ["uvicorn", "app:create_app", "--workers", "4"]
```
-> `docker-python.md`

## Detailed References

- `docker-dockerfile.md` — Multi-stage builds, base images, BuildKit, layer caching, COPY, .dockerignore, HEALTHCHECK, labels, security scanning
- `docker-compose.md` — Services, depends_on, healthchecks, env vars, resource limits, profiles, extensions, secrets, override files, watch mode, scaling
- `docker-volumes.md` — Named vs bind mounts, volume drivers, tmpfs, backups, permissions, cross-platform issues, CoW mechanics
- `docker-lifecycle.md` — Restart policies, graceful shutdown, PID 1, update strategies, security hardening, resource constraints, systemd, cleanup
- `docker-logging.md` — Log drivers, rotation, centralized logging (Loki/EFK), monitoring (Prometheus/cAdvisor), debugging containers, alerts
- `docker-python.md` — Package managers (uv/pip/poetry), base images, multi-stage Python, FastAPI/uvicorn, hot reload, testing, async, Celery, migrations, debugging

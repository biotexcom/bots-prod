# Dev vs prod images, serving and testing in Docker

## Contents

- [7. Dev vs Prod Dockerfile](#7-dev-vs-prod-dockerfile)
- [8. FastAPI/uvicorn in Docker](#8-fastapiuvicorn-in-docker)
- [9. Gunicorn + uvicorn Workers](#9-gunicorn-uvicorn-workers)
- [10. Hot Reload Patterns](#10-hot-reload-patterns)
- [11. Testing in Docker](#11-testing-in-docker)

## 7. Dev vs Prod Dockerfile

**Production checklist**: multi-stage, non-root `USER app`, HEALTHCHECK, `tini`/`--init`, no dev deps, pinned base image codename.

**Dev with compose** — bind mount source, anonymous volume for deps:
```yaml
services:
  api:
    build: { context: ., target: build }
    volumes:
      - ./src:/app/src:cached   # bind mount for hot reload
      - /app/.venv              # anonymous volume preserves installed deps
    environment: { DEBUG: "true" }
    command: ["uvicorn", "app:create_app", "--factory", "--reload", "--host", "0.0.0.0"]
```

Anonymous volume `- /app/.venv` prevents bind mount from hiding the `.venv` built during image build.

## 8. FastAPI/uvicorn in Docker

```dockerfile
# Always exec form — uvicorn receives SIGTERM directly
CMD ["uvicorn", "api_main:create_app", "--factory", \
     "--host", "0.0.0.0", "--port", "8080", \
     "--timeout-graceful-shutdown", "25"]
# Shell form sends SIGTERM to /bin/sh, uvicorn never gets it — NEVER use
```

- **0.0.0.0 mandatory** — uvicorn defaults to 127.0.0.1 (unreachable from outside container)
- **Graceful shutdown**: `--timeout-graceful-shutdown 25` < compose `stop_grace_period: 30s`
- **Health check without curl** (slim images lack curl):
```dockerfile
HEALTHCHECK CMD ["python", "-c", \
    "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]
```

## 9. Gunicorn + uvicorn Workers

```python
# gunicorn.conf.py
import os
bind = "0.0.0.0:8080"
_cpus = len(os.sched_getaffinity(0))       # cgroup-aware, not host CPUs
workers = min(_cpus * 2 + 1, 4)            # cap in containers
worker_class = "uvicorn.workers.UvicornWorker"
worker_tmp_dir = "/dev/shm"                # RAM-backed, avoids disk I/O
preload_app = True                         # shared memory, faster startup
max_requests = 1000                        # restart after N requests (leak protection)
max_requests_jitter = 100                  # prevent synchronized restarts
graceful_timeout = 25
```

**CPU caveat**: `multiprocessing.cpu_count()` returns HOST CPUs (e.g., 8 on 2-core container). Use `os.sched_getaffinity(0)` which respects cgroup limits.

## 10. Hot Reload Patterns

### Bind mount + --reload
```yaml
volumes: ["./src:/app/src:cached"]
command: ["uvicorn", "app:main", "--reload", "--reload-dir", "/app/src"]
```

### Compose Watch (Docker Compose 2.22+)
```yaml
develop:
  watch:
    - action: sync             # file sync without restart
      path: ./src
      target: /app/src
    - action: sync+restart     # sync + restart container
      path: ./config.yaml
      target: /app/config.yaml
    - action: rebuild          # full image rebuild
      path: pyproject.toml
```
Run: `docker compose watch`. Faster than bind mounts on macOS.

## 11. Testing in Docker

```dockerfile
FROM build AS test
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked
CMD ["pytest", "--tb=short", "-q"]
```

```yaml
# compose.test.yaml
services:
  test:
    build: { context: ., target: test }
    depends_on:
      test-db: { condition: service_healthy }
    environment:
      DATABASE_URL: postgresql://test:test@test-db:5432/testdb
    command: ["pytest", "--tb=short", "-q", "-x"]
  test-db:
    image: postgres:18-alpine
    tmpfs: /var/lib/postgresql/data       # RAM for speed
    environment: { POSTGRES_USER: test, POSTGRES_PASSWORD: test, POSTGRES_DB: testdb }
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test"]
      interval: 2s
      timeout: 5s
      retries: 5
```

Run: `docker compose -f compose.test.yaml run --rm test`

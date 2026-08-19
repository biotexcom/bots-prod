# C extensions, wheels and Python container security

## Contents

- [12. C Extensions and Wheels](#12-c-extensions-and-wheels)
- [13. Async Python in Docker](#13-async-python-in-docker)
- [14. Celery Workers](#14-celery-workers)
- [15. Migration Patterns](#15-migration-patterns)
- [16. Debugging](#16-debugging)
- [17. Security](#17-security)

## 12. C Extensions and Wheels

```dockerfile
# Build stage: compiler + dev headers
FROM python:3.14-slim-trixie AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev libffi-dev && rm -rf /var/lib/apt/lists/*
# ... install Python packages ...

# Runtime stage: shared libs only, no compiler
FROM python:3.14-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 libffi8 && rm -rf /var/lib/apt/lists/*
COPY --from=build /app/.venv /app/.venv
```

Prefer binary wheels: `pip install --only-binary=:all: numpy pandas` (fails fast if no wheel exists).

## 13. Async Python in Docker

### Signal handling
Docker sends SIGTERM on `docker stop`. Async Python must handle it explicitly:
```python
import asyncio, signal

async def main():
    loop = asyncio.get_running_loop()
    shutdown = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, shutdown.set)
    server = await start_server()
    await shutdown.wait()
    await server.shutdown()
    await cleanup_connections()

if __name__ == "__main__":
    asyncio.run(main())
```

**STOPSIGNAL**: default SIGTERM is correct. Use `STOPSIGNAL SIGINT` only if app handles `KeyboardInterrupt`.

### uvloop + eager_task_factory
```python
import asyncio, uvloop

async def main():
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    # ...

if __name__ == "__main__":
    uvloop.run(main())  # 2-4x faster event loop
```
uvloop needs glibc — works with slim, breaks on alpine.

## 14. Celery Workers

Same image, different command:
```yaml
services:
  api:
    image: myapp:latest
    command: ["gunicorn", "-c", "gunicorn.conf.py", "api:app"]
  worker:
    image: myapp:latest
    command: ["celery", "-A", "myapp.celery", "worker",
              "--loglevel=info", "--concurrency=4"]
    stop_grace_period: 60s      # time to finish current task
  beat:
    image: myapp:latest
    command: ["celery", "-A", "myapp.celery", "beat", "--loglevel=info"]
    deploy: { replicas: 1 }     # CRITICAL: only one beat instance
  flower:
    image: myapp:latest
    command: ["celery", "-A", "myapp.celery", "flower", "--port=5555"]
    ports: ["5555:5555"]
    profiles: [monitoring]      # only with --profile monitoring
```

Autoscaling: `--autoscale=8,2` (max 8, min 2), `--max-tasks-per-child=100` (leak protection).

## 15. Migration Patterns

### Pattern 1: Entrypoint script
```bash
#!/bin/bash
set -e
python migrate.py
exec "$@"   # exec replaces shell with CMD process (proper PID 1)
```
**Risk**: Runs on every start. Multiple replicas = race condition.

### Pattern 2: Init container (recommended)
```yaml
services:
  migrate:
    image: myapp:latest
    command: ["python", "migrate.py"]
    depends_on: { postgres: { condition: service_healthy } }
  api:
    depends_on: { migrate: { condition: service_completed_successfully } }
```

| Aspect | Entrypoint script | Init container |
|---|---|---|
| Failure handling | App starts even on failure | App blocked until success |
| Multi-replica | Race condition | Runs exactly once |
| Debugging | Mixed logs | Separate container logs |

## 16. Debugging

### debugpy (VS Code)
```dockerfile
FROM build AS debug
RUN pip install debugpy
CMD ["python", "-m", "debugpy", "--listen", "0.0.0.0:5678", "--wait-for-client", "main.py"]
```
```yaml
ports: ["5678:5678"]
```
VS Code: attach to `localhost:5678`, set `pathMappings` `localRoot:workspaceFolder` / `remoteRoot:/app`.

### PyCharm
Settings > Python Interpreter > Add > Docker Compose > select service.

### Interactive pdb
```yaml
stdin_open: true   # -i
tty: true          # -t
```
`docker compose attach api` — then `breakpoint()` works.

## 17. Security

```dockerfile
# Non-root user (mandatory) — fixed UID/GID for consistent ownership
RUN groupadd -g 1001 app && useradd -u 1001 -g app -d /app -s /bin/false app
USER app
```

- **No cache in final image**: `pip install --no-cache-dir`; uv cache mount stays in builder
- **Pin base image digest**: `FROM python:3.14-slim-trixie@sha256:abc123...`
- **Build secrets** (private PyPI, API keys):
```dockerfile
RUN --mount=type=secret,id=pip_index_url \
    PIP_INDEX_URL=$(cat /run/secrets/pip_index_url) pip install -r requirements.txt
```
```bash
docker build --secret id=pip_index_url,src=.pip_index_url .
```
Secrets are not persisted in image layers.

### .dockerignore (mandatory)
```
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.egg-info
dist
build
node_modules
.mypy_cache
.pytest_cache
.ruff_cache
```
Without `.dockerignore`, `COPY . .` sends everything to daemon (slow, may leak secrets).

### Read-only filesystem
```yaml
read_only: true
tmpfs: [/tmp, /app/.cache]
```

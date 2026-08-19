# Docker Container Lifecycle

## Contents

- [1. Restart Policies](#1-restart-policies)
- [2. Graceful Shutdown](#2-graceful-shutdown)
- [3. PID 1 Problem](#3-pid-1-problem)
- [4. Container States and Exit Codes](#4-container-states-and-exit-codes)

## 1. Restart Policies

| Policy | On crash | On `docker stop` | On daemon restart | Use case |
|---|---|---|---|---|
| `no` | Stop | Stop | Stop | One-time tasks, migrations |
| `always` | Restart | Restart | Restart (even if manually stopped) | Critical infra (DB, Redis) |
| `unless-stopped` | Restart | Stop | Stays stopped if was manually stopped | **Production default** |
| `on-failure[:max]` | Restart (exit!=0) | Stop | Stop | Workers, batch jobs |

### Exponential backoff
Docker restarts with backoff: 100ms, 200ms, 400ms... up to 1min cap. Resets after 10s of successful running.

### Compose syntax
```yaml
services:
  app:
    restart: unless-stopped       # production default
  worker:
    restart: "on-failure:5"       # max 5 retries
  db:
    restart: always               # survives daemon restart + manual stop
```

### Daemon restart behavior
- `always`: starts even if manually stopped before daemon restart
- `unless-stopped`: stays stopped if manually stopped before daemon restart
- `on-failure` / `no`: does NOT auto-start on daemon restart

---

## 2. Graceful Shutdown

### Signal sequence
```
docker stop -> SIGTERM -> wait stop_grace_period -> SIGKILL
```

Default `stop_grace_period` is 10 seconds. Always set it explicitly.

### Python signal handling (asyncio)
```python
import asyncio, signal
import structlog
log = structlog.get_logger(__name__)

async def main() -> None:
    loop = asyncio.get_running_loop()
    shutdown_event = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, shutdown_event.set)
    # ... start services ...
    await shutdown_event.wait()
    log.info("shutdown_started")
    await pool.close()
    await redis.aclose()
```

### uvicorn + Compose config
```yaml
services:
  api:
    command: >
      uvicorn api_main:create_app --factory
      --host 0.0.0.0 --port 8000
      --timeout-graceful-shutdown 25
    stop_grace_period: 30s    # must be > --timeout-graceful-shutdown
```

Override default signal: `STOPSIGNAL SIGQUIT` in Dockerfile (used by nginx).

`docker compose down` stops in reverse dependency order: api first, then redis/db.

---

## 3. PID 1 Problem

### Shell form vs exec form
```dockerfile
# CORRECT: exec form - python IS PID 1, receives SIGTERM directly
CMD ["python", "main.py"]

# WRONG: shell form - /bin/sh is PID 1, python is child
# sh does NOT forward signals to children -> SIGTERM lost -> SIGKILL after timeout
CMD python main.py
```

PID 1 must reap zombie child processes. Python does NOT do this by default.

### Solutions

**Option 1: `init: true` in Compose (recommended)**
```yaml
services:
  app:
    init: true    # adds tini as PID 1, forwards signals, reaps zombies
```

**Option 2: tini in Dockerfile**
```dockerfile
RUN apt-get update && apt-get install -y tini && rm -rf /var/lib/apt/lists/*
ENTRYPOINT ["tini", "--"]
CMD ["python", "main.py"]
```

**Option 3: entrypoint script with exec**
```bash
#!/bin/bash
set -e
python -m db_migrate
exec python main.py "$@"   # exec replaces bash with python -> PID 1
```

Use `init: true` when app spawns subprocesses. Not needed for single-process exec form CMD.

---

## 4. Container States and Exit Codes

### State machine
```
created --> running --> stopped --> removed
               |            ^
               v            |
            paused ---------+
```

### Exit codes

| Code | Signal | Meaning | Common cause |
|---|---|---|---|
| 0 | - | Clean exit | Normal shutdown |
| 1 | - | Application error | Unhandled exception, bad config |
| 137 | SIGKILL (128+9) | Forced kill | OOM killer, `docker kill`, timeout after SIGTERM |
| 143 | SIGTERM (128+15) | Graceful stop | `docker stop`, `docker compose down` |
| 126 | - | Permission denied | CMD not executable |
| 127 | - | Command not found | Wrong CMD path |

Diagnose: `docker inspect --format='{{.State.ExitCode}}' name`, `docker logs --tail 50 name`.

---

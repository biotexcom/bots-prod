# ENTRYPOINT vs CMD, HEALTHCHECK, COPY and labels

## Contents

- [7. ENTRYPOINT vs CMD](#7-entrypoint-vs-cmd)
- [8. HEALTHCHECK instruction](#8-healthcheck-instruction)
- [9. COPY strategies](#9-copy-strategies)
- [10. Labels and OCI metadata](#10-labels-and-oci-metadata)

## 7. ENTRYPOINT vs CMD

### Exec form vs shell form

```dockerfile
# EXEC FORM (always prefer)
CMD ["python", "main.py"]
# python is PID 1, receives SIGTERM directly

# SHELL FORM (avoid)
CMD python main.py
# Equivalent to: /bin/sh -c "python main.py"
# sh is PID 1, python is child, SIGTERM goes to sh (python never sees it)
```

**Always use exec form.** Shell form prevents graceful shutdown.

### Combination pattern

```dockerfile
ENTRYPOINT ["uvicorn"]
CMD ["api_main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
```

ENTRYPOINT = fixed executable. CMD = default arguments (overridable at `docker run`).

### Signal handling

```dockerfile
# For aiogram polling (responds to SIGINT)
STOPSIGNAL SIGINT

# For apps that don't handle signals (use tini as PID 1 init)
RUN apt-get update && apt-get install -y --no-install-recommends tini
ENTRYPOINT ["tini", "--"]
CMD ["python", "main.py"]
```

`tini` reaps zombie processes and forwards signals. Use when the app doesn't handle SIGTERM/SIGINT properly.

---

## 8. HEALTHCHECK instruction

```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", \
         "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
```

### Parameters

| Parameter | Default | Recommended | Purpose |
|---|---|---|---|
| `--interval` | 30s | 30s | Time between checks |
| `--timeout` | 30s | 5s | Max time for single check (reduce from default) |
| `--start-period` | 0s | 30s | Grace period during startup (failures don't count) |
| `--start-interval` | 5s (Docker 25+) | 5s | Faster checks during start-period |
| `--retries` | 3 | 3 | Consecutive failures before "unhealthy" |

### Why urllib, not curl

- `curl` requires installing curl in the image (+5MB)
- Python's `urllib` is always available -- zero extra dependencies
- For images without Python (Go, Rust), use `wget` (smaller than curl)

### Container states

- **starting**: within start-period, health failures ignored
- **healthy**: check passed
- **unhealthy**: retries consecutive failures exceeded

Compose `depends_on.condition: service_healthy` waits for healthy state.

---

## 9. COPY strategies

### COPY vs ADD

| Feature | COPY | ADD |
|---|---|---|
| Copy files | Yes | Yes |
| Auto-extract .tar.gz | No | Yes |
| Download URLs | No | Yes (but prefer curl) |
| Predictable | Yes | No (magic behavior) |

**Always use COPY.** Only use ADD when you specifically need tar auto-extraction.

### --link flag

```dockerfile
COPY --link --from=build /app /app
```

Creates an independent layer not chained to previous layers. Benefits:
- Layer is cached even when earlier layers change (e.g., apt-get update)
- Enables better parallelism in builds
- Slightly faster rebuilds

Use `--link` on all COPY instructions unless you need to overwrite files from a previous layer in the same stage.

### Copy order for cache optimization

```dockerfile
# Dependencies first (changes rarely)
COPY uv.lock pyproject.toml ./
RUN uv sync --locked --no-dev

# Source code last (changes every commit)
COPY . .
```

---

## 10. Labels and OCI metadata

### Standard OCI annotations

```dockerfile
LABEL org.opencontainers.image.title="call-bot" \
      org.opencontainers.image.description="Telegram bot for call management" \
      org.opencontainers.image.source="https://github.com/myorg/call-bot" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.licenses="MIT"
```

### Dynamic labels from CI

```dockerfile
ARG BUILD_DATE
ARG GIT_SHA
ARG VERSION

LABEL org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.version="${VERSION}"
```

Build command:
```bash
docker build \
  --build-arg BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ) \
  --build-arg GIT_SHA=$(git rev-parse HEAD) \
  --build-arg VERSION=$(git describe --tags) .
```

Inspect labels: `docker inspect --format='{{json .Config.Labels}}' myapp`

---

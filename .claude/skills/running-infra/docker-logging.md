# Docker Logging and Monitoring Reference

## Contents

- [1. Logging Drivers](#1-logging-drivers)
- [2. Log Rotation](#2-log-rotation)
- [3. docker logs Command](#3-docker-logs-command)
- [4. 12-Factor Logging](#4-12-factor-logging)

## 1. Logging Drivers

| Driver | Pros | Cons | Use case |
|---|---|---|---|
| `json-file` | Default, `docker logs` works | **No rotation by default** — disk fill risk | Dev, small prod with rotation |
| `local` | Built-in rotation (100MB), compressed | Slightly less tooling | **Recommended default** |
| `journald` | systemd integration, structured | Linux only | systemd-based servers |
| `syslog` | Standard protocol, remote servers | `docker logs` NOT work | Central syslog infra |
| `fluentd` | Flexible routing, buffering | Extra infrastructure | Large-scale prod |
| `none` | Zero overhead | No logs | Sidecar containers |

Per-container override:
```yaml
services:
  app:
    logging:
      driver: local
      options:
        max-size: "50m"
        max-file: "5"
```

## 2. Log Rotation

**CRITICAL**: `json-file` has NO default rotation. Logs grow unbounded until disk is full.

### Per-container (compose)
```yaml
logging:
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"
    compress: "true"     # gzip rotated files (Docker 20.10+)
```

### Global defaults (daemon.json)
```json
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
```

**CRITICAL**: daemon.json changes only apply to **newly created** containers. Recreate with `docker compose up -d --force-recreate`.

### `local` driver defaults (no config needed)
20MB per file (compressed), 5 files = ~100MB per container.

### Recommended rotation by workload
| Workload | max-size | max-file | Total |
|---|---|---|---|
| Low-volume | 10m | 3 | 30MB |
| Standard | 50m | 5 | 250MB |
| High-volume API | 100m | 10 | 1GB |

## 3. docker logs Command

```bash
docker logs mycontainer                    # all logs
docker logs -f --tail 100 mycontainer      # follow from last 100
docker logs --since 2h mycontainer         # last 2 hours
docker logs --since 1h --until 30m mycontainer  # time window
docker logs -t mycontainer                 # prepend timestamps
```

### Filtering and parsing
```bash
docker logs mycontainer 2>&1 | grep ERROR
docker logs mycontainer 2>&1 | jq .                          # parse JSON
docker logs mycontainer 2>&1 | jq 'select(.level == "error")'
docker logs --since 1h mycontainer 2>&1 | grep -c ERROR      # count errors
```

### Docker Compose logs
```bash
docker compose logs -f bot api            # follow specific services
docker compose logs --tail 50 bot         # last 50 lines
docker compose logs --since 1h            # all services, last hour
docker compose logs --no-log-prefix bot   # without service name prefix
```

**NOTE**: `docker logs` only works with `json-file`, `local`, and `journald` drivers.

## 4. 12-Factor Logging

- Apps write to **stdout/stderr only** -- never log files inside containers
- Produce **structured JSON** for machine parsing
- Log aggregation is infrastructure concern, not app concern

```dockerfile
# BAD
CMD ["python", "app.py", "--log-file", "/var/log/app.log"]
# GOOD
ENV PYTHONUNBUFFERED=1
CMD ["python", "app.py"]
```

Python structlog JSON config:
```python
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.ExceptionRenderer(),
        structlog.processors.JSONRenderer(),
    ],
)
```

**PYTHONUNBUFFERED=1** -- required in containers, Python buffers stdout by default.
